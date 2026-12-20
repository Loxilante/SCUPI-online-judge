"""在一次性 Docker 容器中编译和运行学生代码。

隔离措施由 _docker_command 的参数保证，容器内的降权和计量见 backend/sandbox/。
源码、编译产物和输入输出都通过 stdin/stdout 传递，不挂载宿主机目录。
"""
import base64
import json
import logging
import shlex
import subprocess
import uuid
from dataclasses import dataclass, field

from django.conf import settings

logger = logging.getLogger(__name__)

# 语言运行时自身的内存开销不应算在学生头上，低于此值的限制会被抬高到此值
MEMORY_FLOOR_KB = {'cpp': 16 * 1024, 'java': 128 * 1024}
# 容器内存上限 = 题目限制 + 此值，留给 runner 进程和 tmpfs 中的输入输出
MEMORY_OVERHEAD_MB = 96
COMPILE_MEMORY_MB = 1024
COMPILE_TIMEOUT_SECONDS = 90
# 除程序自身的运行时间外，留给启动和销毁容器的时间
CONTAINER_OVERHEAD_SECONDS = 30


class SandboxError(Exception):
    """判题系统自身的故障，与学生代码无关。"""


@dataclass(frozen=True)
class CompileResult:
    ok: bool
    message: str = ''
    artifacts: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class RunResult:
    exit_code: int
    signal: int
    timed_out: bool
    cpu_ms: int
    wall_ms: int
    max_rss_kb: int
    output_truncated: bool
    stdout: str
    stderr: str
    time_limit_ms: int
    memory_limit_kb: int


def _docker_command(name, memory_mb):
    return [
        'docker', 'run', '--rm', '--interactive', '--name', name,
        '--pull', 'never',
        '--network', 'none',
        '--read-only',
        '--tmpfs', '/work:rw,exec,nosuid,nodev,size=192m,mode=0755',
        '--tmpfs', '/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777',
        '--memory', f'{memory_mb}m', '--memory-swap', f'{memory_mb}m',
        '--cpus', '1',
        '--pids-limit', '128',
        '--ulimit', 'nofile=256:256',
        '--cap-drop', 'ALL',
        # runner 只需要这三项：切换到非特权用户，以及结束该用户的进程
        '--cap-add', 'SETUID', '--cap-add', 'SETGID', '--cap-add', 'KILL',
        '--security-opt', 'no-new-privileges',
        settings.SANDBOX_IMAGE,
    ]


def _invoke(request, memory_mb, timeout):
    name = f'scupioj-{uuid.uuid4().hex}'
    try:
        process = subprocess.run(
            _docker_command(name, memory_mb),
            input=json.dumps(request).encode(), capture_output=True, timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired:
        # 结束 docker 客户端并不会停止容器
        subprocess.run(['docker', 'kill', name], capture_output=True, timeout=30, check=False)
        raise SandboxError('沙箱容器超时未结束') from None
    except OSError as error:
        raise SandboxError(f'无法执行 docker：{error}') from error

    if process.returncode != 0:
        detail = process.stderr.decode('utf-8', 'replace').strip()[-2000:]
        raise SandboxError(f'沙箱容器异常退出（{process.returncode}）：{detail}')
    try:
        return json.loads(process.stdout)
    except ValueError:
        raise SandboxError('沙箱返回了无法解析的结果') from None


def compile_code(language, files):
    request = {
        'action': 'compile',
        'language': language,
        'files': {
            name: base64.b64encode(content.encode('utf-8', 'replace')).decode()
            for name, content in files.items()
        },
    }
    result = _invoke(request, COMPILE_MEMORY_MB, COMPILE_TIMEOUT_SECONDS)
    return CompileResult(result['ok'], result['message'], result.get('artifacts', {}))


def run_program(language, artifacts, args, stdin, time_limit_ms, memory_limit_kb):
    """运行编译产物。time_limit_ms 限制的是 CPU 时间，墙钟时间另有较宽的上限。"""
    memory_limit_kb = max(int(memory_limit_kb), MEMORY_FLOOR_KB[language])
    time_limit_ms = max(int(time_limit_ms), 1)
    wall_limit_ms = time_limit_ms * 2 + 1000
    request = {
        'action': 'run',
        'language': language,
        'artifacts': artifacts,
        'args': split_arguments(args),
        'stdin': base64.b64encode((stdin or '').encode('utf-8', 'replace')).decode(),
        'cpu_limit_ms': time_limit_ms,
        'wall_limit_ms': wall_limit_ms,
        'memory_limit_kb': memory_limit_kb,
    }
    result = _invoke(
        request,
        memory_limit_kb // 1024 + MEMORY_OVERHEAD_MB,
        wall_limit_ms / 1000 + CONTAINER_OVERHEAD_SECONDS,
    )
    return RunResult(**result, time_limit_ms=time_limit_ms, memory_limit_kb=memory_limit_kb)


def split_arguments(args):
    """按空白切分命令行参数，支持用引号包住含空格的参数。"""
    try:
        return shlex.split(args or '')
    except ValueError:  # 引号不配对，按普通字符处理
        return (args or '').split()
