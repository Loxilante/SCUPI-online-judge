# 判题沙箱镜像。容器由判题 worker 按 assignment/judging/sandbox.py 中的参数启动，
# 每次编译、每个测试用例各用一个全新的容器。
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends g++ openjdk-17-jdk-headless python3 \
    && rm -rf /var/lib/apt/lists/*

COPY launcher.c runner.py /opt/judge/
RUN g++ --version \
    && gcc -O2 -Wall -Wextra -Werror -o /opt/judge/launcher /opt/judge/launcher.c \
    && chmod 0700 /opt/judge \
    && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin sandbox

# 必须是 1 号进程，原因见 launcher.c 中的 kill_everything_else
ENTRYPOINT ["python3", "-I", "/opt/judge/runner.py"]
