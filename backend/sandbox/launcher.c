/*
 * 以非特权用户运行一个程序，施加资源限制并报告资源用量。
 *
 * 由容器内以 root 运行的 runner.py 调用：
 *   launcher UID CWD STDIN STDOUT STDERR WALL_MS CPU_S FSIZE_BYTES -- PROGRAM [ARGS...]
 *
 * 结果以一行 JSON 写到自身的 stdout。被运行的程序拿不到这个描述符，因此无法伪造结果。
 *
 * 单独用 C 实现而不是直接在 Python 里 fork，是因为 Linux 会把 exec 之前的常驻内存
 * 计入 ru_maxrss：从 Python 直接启动会让每个程序的内存读数都虚高约 10 MB。
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static void die(const char *what) {
    fprintf(stderr, "launcher: %s: %s\n", what, strerror(errno));
    exit(2);
}

static long long now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
}

static long parse_number(const char *text) {
    char *end = NULL;
    errno = 0;
    long value = strtol(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0' || value < 0) {
        errno = EINVAL;
        die(text);
    }
    return value;
}

/* 通过 exec 时自动关闭的管道，把 exec 之前的失败告诉父进程，以便与程序自己的退出码区分。 */
static void child_fail(int error_fd) {
    int code = errno;
    ssize_t ignored = write(error_fd, &code, sizeof code);
    (void)ignored;
    _exit(127);
}

static void set_limit(int error_fd, int resource, rlim_t soft, rlim_t hard) {
    struct rlimit limit = {.rlim_cur = soft, .rlim_max = hard};
    if (setrlimit(resource, &limit) != 0) child_fail(error_fd);
}

/*
 * 清理程序留下的后台进程。kill(-1) 不会影响调用者和容器的 1 号进程 (runner.py)，
 * 所以容器不能使用 docker run --init，否则 runner.py 不再是 1 号进程，会被一并杀掉。
 */
static void kill_everything_else(void) {
    for (int i = 0; i < 20; i++) {
        if (kill(-1, SIGKILL) != 0 && errno == ESRCH) return;
        usleep(1000);
    }
}

int main(int argc, char *argv[]) {
    if (argc < 11 || strcmp(argv[9], "--") != 0) {
        fprintf(stderr, "launcher: bad usage\n");
        return 2;
    }
    const uid_t uid = (uid_t)parse_number(argv[1]);
    const char *cwd = argv[2];
    const long wall_ms = parse_number(argv[6]);
    const rlim_t cpu_seconds = (rlim_t)parse_number(argv[7]);
    const rlim_t file_bytes = (rlim_t)parse_number(argv[8]);
    char **command = &argv[10];

    const int in_fd = open(argv[3], O_RDONLY | O_CLOEXEC);
    if (in_fd < 0) die("open stdin");
    const int out_fd = open(argv[4], O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
    if (out_fd < 0) die("open stdout");
    const int err_fd = open(argv[5], O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
    if (err_fd < 0) die("open stderr");

    int error_pipe[2];
    if (pipe2(error_pipe, O_CLOEXEC) != 0) die("pipe2");

    /* 阻塞 SIGCHLD 后用 sigtimedwait 等待，子进程一退出就能返回，不需要轮询。 */
    sigset_t chld, previous;
    sigemptyset(&chld);
    sigaddset(&chld, SIGCHLD);
    if (sigprocmask(SIG_BLOCK, &chld, &previous) != 0) die("sigprocmask");

    const long long started = now_ms();
    const pid_t pid = fork();
    if (pid < 0) die("fork");

    if (pid == 0) {
        const int error_fd = error_pipe[1];
        sigprocmask(SIG_SETMASK, &previous, NULL);
        if (setsid() < 0) child_fail(error_fd);

        /* 内存耗尽时让内核优先杀掉这个程序，而不是 runner。 */
        const int oom_fd = open("/proc/self/oom_score_adj", O_WRONLY | O_CLOEXEC);
        if (oom_fd < 0 || write(oom_fd, "1000", 4) != 4) child_fail(error_fd);

        if (chdir(cwd) != 0) child_fail(error_fd);
        if (dup2(in_fd, STDIN_FILENO) < 0 || dup2(out_fd, STDOUT_FILENO) < 0 ||
            dup2(err_fd, STDERR_FILENO) < 0) {
            child_fail(error_fd);
        }

        set_limit(error_fd, RLIMIT_CORE, 0, 0);
        set_limit(error_fd, RLIMIT_CPU, cpu_seconds, cpu_seconds + 1);
        set_limit(error_fd, RLIMIT_FSIZE, file_bytes, file_bytes);

        if (setgroups(0, NULL) != 0) child_fail(error_fd);
        if (setresgid(uid, uid, uid) != 0) child_fail(error_fd);
        if (setresuid(uid, uid, uid) != 0) child_fail(error_fd);
        if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0) child_fail(error_fd);
        umask(022);

        /* 除 0/1/2 外的描述符都不留给程序，尤其是 launcher 与 runner 通信用的那些。 */
        const long max_fd = sysconf(_SC_OPEN_MAX);
        for (int fd = 3; fd < (max_fd > 0 && max_fd < 65536 ? max_fd : 65536); fd++) {
            const int flags = fcntl(fd, F_GETFD);
            if (flags >= 0) fcntl(fd, F_SETFD, flags | FD_CLOEXEC);
        }

        char *const environment[] = {
            "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
            "HOME=/tmp", "LANG=C.UTF-8", "LC_ALL=C.UTF-8", NULL};
        execvpe(command[0], command, environment);
        child_fail(error_fd);
    }

    close(error_pipe[1]);
    const long long deadline = started + wall_ms;
    int status = 0;
    int timed_out = 0;
    struct rusage usage;
    memset(&usage, 0, sizeof usage);

    for (;;) {
        const pid_t done = wait4(pid, &status, WNOHANG, &usage);
        if (done == pid) break;
        if (done < 0 && errno != EINTR) die("wait4");

        const long long remaining = deadline - now_ms();
        if (remaining <= 0) {
            timed_out = 1;
            kill(pid, SIGKILL);
            while (wait4(pid, &status, 0, &usage) < 0) {
                if (errno != EINTR) die("wait4");
            }
            break;
        }
        const struct timespec timeout = {.tv_sec = remaining / 1000,
                                         .tv_nsec = (remaining % 1000) * 1000000};
        sigtimedwait(&chld, NULL, &timeout);
    }
    const long long elapsed = now_ms() - started;
    kill_everything_else();

    int exec_error = 0;
    if (read(error_pipe[0], &exec_error, sizeof exec_error) == (ssize_t)sizeof exec_error) {
        errno = exec_error;
        die("cannot start program");
    }

    const long long cpu_ms =
        (long long)(usage.ru_utime.tv_sec + usage.ru_stime.tv_sec) * 1000 +
        (usage.ru_utime.tv_usec + usage.ru_stime.tv_usec) / 1000;

    printf("{\"exit_code\": %d, \"signal\": %d, \"timed_out\": %s, "
           "\"wall_ms\": %lld, \"cpu_ms\": %lld, \"max_rss_kb\": %ld}\n",
           WIFEXITED(status) ? WEXITSTATUS(status) : -1,
           WIFSIGNALED(status) ? WTERMSIG(status) : 0,
           timed_out ? "true" : "false", elapsed, cpu_ms, usage.ru_maxrss);
    return 0;
}
