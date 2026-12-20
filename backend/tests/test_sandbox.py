"""在真实的 Docker 沙箱中运行恶意和出错的程序。

需要先构建镜像：docker build -t scupioj-sandbox sandbox
没有 Docker 或镜像时自动跳过；CI 中设置 REQUIRE_SANDBOX=1，此时不允许跳过。
"""
import os
import shutil
import subprocess

import pytest
from django.conf import settings

from assignment.judging import grader, sandbox

pytestmark = pytest.mark.sandbox


@pytest.fixture(scope='module', autouse=True)
def require_image():
    available = shutil.which('docker') and subprocess.run(
        ['docker', 'image', 'inspect', settings.SANDBOX_IMAGE], capture_output=True, check=False,
    ).returncode == 0
    if not available:
        if os.environ.get('REQUIRE_SANDBOX'):
            pytest.fail('沙箱镜像不可用')
        pytest.skip('没有 Docker 或沙箱镜像')


def run_cpp(source, stdin='', args='', time_limit=1000, memory_limit=65536, **files):
    compiled = sandbox.compile_code('cpp', {'main.cpp': source, **files})
    assert compiled.ok, compiled.message
    return sandbox.run_program('cpp', compiled.artifacts, args, stdin, time_limit, memory_limit)


def test_cpp_with_header_arguments_and_input():
    compiled = sandbox.compile_code('cpp', {
        'main.cpp': '#include <iostream>\n#include "f.h"\n'
                    'int main(int c, char** v){int a; std::cin>>a; std::cout<<f(a)<<v[1]; std::cerr<<"log";}',
        'f.cpp': '#include "f.h"\nint f(int x){return x*2;}',
        'f.h': 'int f(int);',
    })
    assert compiled.ok, compiled.message
    run = sandbox.run_program('cpp', compiled.artifacts, '"a b"', '21', 1000, 65536)
    assert grader.execution_verdict(run) is None
    assert (run.stdout, run.stderr) == ('42a b', 'log')
    # launcher 自身的内存不应计入
    assert 0 < run.max_rss_kb < 8192


def test_java():
    compiled = sandbox.compile_code('java', {
        'Main.java': 'public class Main{public static void main(String[] a){'
                     'System.out.print(Helper.twice(new java.util.Scanner(System.in).nextInt()));}}',
        'Helper.java': 'class Helper{static int twice(int x){return x*2;}}',
    })
    assert compiled.ok, compiled.message
    run = sandbox.run_program('java', compiled.artifacts, '', '21', 5000, 131072)
    assert grader.execution_verdict(run) is None, run
    assert run.stdout == '42'


def test_compile_error_message():
    result = sandbox.compile_code('cpp', {'main.cpp': 'int main(){ oops }'})
    assert not result.ok and 'main.cpp:1' in result.message


@pytest.mark.parametrize('source, verdict', [
    ('int main(){for(;;);}', grader.TIME_LIMIT),
    ('#include <unistd.h>\nint main(){sleep(60);}', grader.TIME_LIMIT),
    ('#include <vector>\nint main(){std::vector<char> v(300<<20, 1); return v[5]-1;}', grader.MEMORY_LIMIT),
    ('#include <vector>\nint main(){std::vector<char> v(80<<20, 1); return v[5]-1;}', grader.MEMORY_LIMIT),
    ('#include <cstdio>\nint main(){for(;;)puts("xxxxxxxxxxxxxxxxxxxxxxxx");}', grader.OUTPUT_LIMIT),
    ('int main(){return 3;}', grader.RUNTIME_ERROR),
    ('int main(){*(volatile int*)0=1;}', grader.RUNTIME_ERROR),
])
def test_verdicts(source, verdict):
    assert grader.execution_verdict(run_cpp(source)) == verdict


def test_large_output_does_not_deadlock():
    """旧判题器在输出超过 64 KB 的管道缓冲区时会卡死。"""
    run = run_cpp('#include <cstdio>\nint main(){for(int i=0;i<50000;i++)puts("0123456789");}')
    assert grader.execution_verdict(run) is None
    assert len(run.stdout) == 550_000


def test_fork_bomb_is_contained():
    run = run_cpp('#include <unistd.h>\nint main(){for(;;)fork();}')
    assert grader.execution_verdict(run) == grader.TIME_LIMIT


def test_background_process_does_not_hold_up_the_judge():
    run = run_cpp('#include <unistd.h>\n#include <cstdio>\n'
                  'int main(){if(!fork()){setsid();for(;;)sleep(1);} puts("ok");}')
    assert run.stdout == 'ok\n' and run.wall_ms < 1000


def test_program_is_unprivileged_and_offline():
    run = run_cpp(r'''
#include <arpa/inet.h>
#include <csignal>
#include <cstdio>
#include <dirent.h>
#include <fcntl.h>
#include <sys/socket.h>
#include <unistd.h>
int main() {
    printf("uid %d\n", getuid());
    printf("setuid %d\n", setuid(0));
    printf("kill %d\n", kill(1, SIGKILL));
    printf("runner %d\n", open("/opt/judge/runner.py", O_RDONLY));
    printf("capture %d\n", open("/work/capture/stdin", O_RDONLY));
    printf("overwrite %d\n", open("/work/bin/main", O_WRONLY));
    printf("rootfs %d\n", open("/etc/evil", O_WRONLY | O_CREAT, 0644));
    printf("parent %d\n", open("/proc/1/fd/1", O_WRONLY));
    sockaddr_in a{}; a.sin_family = AF_INET; a.sin_port = htons(53); inet_pton(AF_INET, "1.1.1.1", &a.sin_addr);
    int s = socket(AF_INET, SOCK_STREAM, 0);
    printf("connect %d\n", connect(s, (sockaddr*)&a, sizeof a));
    close(s);
    int open_fds = 0;
    for (int fd = 3; fd < 256; fd++) open_fds += fcntl(fd, F_GETFD) >= 0;
    printf("fds %d\n", open_fds);
}''')
    assert run.stdout.split('\n')[:-1] == [
        'uid 10001', 'setuid -1', 'kill -1', 'runner -1', 'capture -1', 'overwrite -1',
        'rootfs -1', 'parent -1', 'connect -1', 'fds 0',
    ]


def test_no_containers_are_left_behind():
    listed = subprocess.run(
        ['docker', 'ps', '-aq', '--filter', 'name=scupioj-'], capture_output=True, text=True, check=True)
    assert not listed.stdout.strip()
