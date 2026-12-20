import os
import secrets

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from user.roles import ADMINISTRATOR, ROLES, STUDENT, TEACHER

DEMO_USERS = [('demo_teacher', '李四', TEACHER), ('demo_student', '王五', STUDENT)]


class Command(BaseCommand):
    help = '初始化站点：创建角色组和管理员账号。可以重复执行，不会改动已有账号。'

    def add_arguments(self, parser):
        parser.add_argument('--username', default='admin', help='管理员用户名，默认 admin')
        parser.add_argument('--demo', action='store_true', help='另外创建演示用的教师和学生，仅限 DEBUG 模式')

    @transaction.atomic
    def handle(self, *args, username, demo, **options):
        if demo and not settings.DEBUG:
            raise CommandError('--demo 只能在 DJANGO_DEBUG=true 时使用')

        for role in ROLES:
            Group.objects.get_or_create(name=role)

        # 密码取自环境变量，没有设置时随机生成并只显示这一次
        self.create(username, '管理员', ADMINISTRATOR, os.environ.get('OJ_ADMIN_PASSWORD'), superuser=True)
        if demo:
            for demo_username, first_name, role in DEMO_USERS:
                self.create(demo_username, first_name, role)
        self.stdout.write(self.style.SUCCESS('Successfully initialized the site'))

    def create(self, username, first_name, role, password=None, superuser=False):
        if User.objects.filter(username=username).exists():
            self.stdout.write(f'{username} 已存在，跳过')
            return
        generated = not password
        password = password or secrets.token_urlsafe(12)
        user = User.objects.create_user(
            username=username, password=password, first_name=first_name,
            is_staff=superuser, is_superuser=superuser,
        )
        user.groups.add(Group.objects.get(name=role))
        note = f'，密码：{password}' if generated else ''
        self.stdout.write(f'已创建 {role} {username}{note}')
