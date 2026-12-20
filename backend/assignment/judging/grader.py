"""根据沙箱的运行结果给出判定。"""
import signal as signals
from dataclasses import dataclass

from . import sandbox

ACCEPTED = 'Accepted'
WRONG_ANSWER = 'Wrong Answer'
TIME_LIMIT = 'Time Limit Exceeded'
MEMORY_LIMIT = 'Memory Limit Exceeded'
OUTPUT_LIMIT = 'Output Limit Exceeded'
RUNTIME_ERROR = 'Runtime Error'

SIGKILL = 9
SIGXCPU = 24


@dataclass(frozen=True)
class GradeResult:
    score: int
    comment: str


def normalize_output(text):
    return text.replace('\r\n', '\n').strip()


def execution_verdict(run):
    """判断程序是否正常运行完毕。正常时返回 None，否则返回失败原因。"""
    if run.timed_out or run.signal == SIGXCPU or run.cpu_ms > run.time_limit_ms:
        return TIME_LIMIT
    # 没有超时却收到 SIGKILL，说明是被内核因内存耗尽而结束
    if run.max_rss_kb > run.memory_limit_kb or run.signal == SIGKILL:
        return MEMORY_LIMIT
    if run.output_truncated:
        return OUTPUT_LIMIT
    if run.signal or run.exit_code != 0:
        return RUNTIME_ERROR
    return None


def describe_exit(run):
    if not run.signal:
        return f'exit code {run.exit_code}'
    try:
        return signals.Signals(run.signal).name
    except ValueError:
        return f'signal {run.signal}'


def grade(language, files, cases):
    """编译一次，然后逐个运行测试用例。

    反馈中只包含判定、用时和内存，不包含程序输出，避免学生借此套取隐藏的测试输入。
    """
    compiled = sandbox.compile_code(language, files)
    if not compiled.ok:
        return GradeResult(0, f'Compile Error\n{compiled.message}')

    score = 0
    lines = []
    for number, case in enumerate(cases, start=1):
        run = sandbox.run_program(
            language, compiled.artifacts, case.command_line_arguments, case.standard_input,
            case.time_limit, case.space_limit,
        )
        verdict = execution_verdict(run)
        if verdict is None:
            matched = normalize_output(run.stdout) == normalize_output(case.standard_output)
            verdict = ACCEPTED if matched else WRONG_ANSWER
        if verdict == ACCEPTED:
            score += case.score
        detail = f' ({describe_exit(run)})' if verdict == RUNTIME_ERROR else ''
        lines.append(f'#{number} {verdict}{detail}  {run.cpu_ms} ms  {run.max_rss_kb} KB')
    return GradeResult(score, '\n'.join(lines))
