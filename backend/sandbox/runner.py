"""沙箱容器的入口：从 stdin 读取一个 JSON 请求，向 stdout 写出一个 JSON 结果。

每个容器只处理一个请求，处理完即销毁。请求有两种：

    {"action": "compile", "language": ..., "files": {文件名: base64}}
    {"action": "run", "language": ..., "artifacts": {路径: base64}, "args": [...],
     "stdin": base64, "cpu_limit_ms": ..., "wall_limit_ms": ..., "memory_limit_kb": ...}

本进程以容器内的 root 身份运行，学生代码由 launcher 降权到 SANDBOX_UID 后运行，
因此学生代码无法读写本进程的内存、描述符和结果文件。
期望输出从不进入容器，由判题端在容器外比较。
"""
import base64
import json
import os
import pathlib
import subprocess
import sys

LAUNCHER = "/opt/judge/launcher"
SANDBOX_UID = 10001

WORK = pathlib.Path("/work")
SOURCE = WORK / "src"
OUTPUT = WORK / "out"
PROGRAM = WORK / "bin"
SCRATCH = WORK / "run"
CAPTURE = WORK / "capture"

COMPILE_CPU_MS = 30_000
COMPILE_WALL_MS = 60_000
COMPILE_FILE_BYTES = 64 * 1024 * 1024
MAX_ARTIFACT_BYTES = 32 * 1024 * 1024
MAX_OUTPUT_BYTES = 1024 * 1024
MAX_COMPILE_MESSAGE = 8000


def compile_command(language, names):
    if language == "cpp":
        units = [name for name in names if name.endswith((".cpp", ".cc", ".cxx"))]
        return units, ["g++", *units, "-o", str(OUTPUT / "main")]
    if language == "java":
        # -proc:none 禁止注解处理器，避免编译阶段执行学生代码
        return names, ["javac", "-encoding", "UTF-8", "-proc:none", "-d", str(OUTPUT), *names]
    raise ValueError(f"unsupported language: {language}")


def run_command(language, memory_limit_kb):
    if language == "cpp":
        return [str(PROGRAM / "main")]
    if language == "java":
        return [
            "java", "-XX:+UseSerialGC", "-XX:-UsePerfData", f"-Xmx{memory_limit_kb}k",
            "-cp", str(PROGRAM), "Main",
        ]
    raise ValueError(f"unsupported language: {language}")


def make_directory(path, mode):
    path.mkdir()
    path.chmod(mode)


def write_files(root, files, mode):
    for name, content in files.items():
        relative = pathlib.PurePosixPath(name)
        if relative.is_absolute() or not relative.parts or ".." in relative.parts:
            raise ValueError(f"unsafe path: {name!r}")
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(base64.b64decode(content))
        target.chmod(mode)


def read_limited(path, limit):
    with open(path, "rb") as stream:
        return stream.read(limit)


def launch(command, cwd, stdin, cpu_ms, wall_ms, file_bytes):
    make_directory(CAPTURE, 0o700)
    stdin_path = CAPTURE / "stdin"
    stdin_path.write_bytes(stdin)
    cpu_seconds = -(-cpu_ms // 1000) + 1
    process = subprocess.run(
        [
            LAUNCHER, str(SANDBOX_UID), str(cwd), str(stdin_path),
            str(CAPTURE / "stdout"), str(CAPTURE / "stderr"),
            str(wall_ms), str(cpu_seconds), str(file_bytes), "--", *command,
        ],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
    )
    if process.returncode != 0:
        raise RuntimeError(process.stderr.strip() or f"launcher exited {process.returncode}")
    return json.loads(process.stdout)


def handle_compile(request):
    make_directory(SOURCE, 0o755)
    make_directory(OUTPUT, 0o777)
    write_files(SOURCE, request["files"], 0o644)

    units, command = compile_command(request["language"], sorted(request["files"]))
    if not units:
        return {"ok": False, "message": "没有可编译的源文件"}

    usage = launch(command, SOURCE, b"", COMPILE_CPU_MS, COMPILE_WALL_MS, COMPILE_FILE_BYTES)
    message = b"".join(
        read_limited(CAPTURE / name, MAX_COMPILE_MESSAGE) for name in ("stderr", "stdout")
    ).decode("utf-8", "replace")[:MAX_COMPILE_MESSAGE]

    if usage["timed_out"] or usage["signal"]:
        return {"ok": False, "message": "编译超出时间或资源限制\n" + message}
    if usage["exit_code"] != 0:
        return {"ok": False, "message": message}

    artifacts = {}
    total = 0
    for path in sorted(OUTPUT.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        total += path.stat().st_size
        if total > MAX_ARTIFACT_BYTES:
            return {"ok": False, "message": "编译产物过大"}
        artifacts[path.relative_to(OUTPUT).as_posix()] = base64.b64encode(path.read_bytes()).decode()
    return {"ok": True, "message": message, "artifacts": artifacts}


def handle_run(request):
    make_directory(PROGRAM, 0o755)
    make_directory(SCRATCH, 0o777)
    write_files(PROGRAM, request["artifacts"], 0o755)

    command = run_command(request["language"], request["memory_limit_kb"]) + request["args"]
    usage = launch(
        command, SCRATCH, base64.b64decode(request["stdin"]),
        request["cpu_limit_ms"], request["wall_limit_ms"], MAX_OUTPUT_BYTES,
    )
    stdout = read_limited(CAPTURE / "stdout", MAX_OUTPUT_BYTES)
    stderr = read_limited(CAPTURE / "stderr", MAX_OUTPUT_BYTES)
    return {
        **usage,
        "output_truncated": max(len(stdout), len(stderr)) >= MAX_OUTPUT_BYTES,
        "stdout": stdout.decode("utf-8", "replace"),
        "stderr": stderr.decode("utf-8", "replace"),
    }


def main():
    os.umask(0o022)
    request = json.load(sys.stdin)
    handler = {"compile": handle_compile, "run": handle_run}[request["action"]]
    json.dump(handler(request), sys.stdout)


if __name__ == "__main__":
    main()
