@echo off
rem 本地开发启动脚本：先启动 Redis 和判题 worker，再启动 Web 服务
docker compose up -d
python manage.py migrate
rem Windows 不支持 celery 默认的 prefork，使用线程池
start "scupioj worker" celery -A scupioj worker -l info -Q judge,ai --pool=threads --concurrency=4
python manage.py runserver 127.0.0.1:8000
