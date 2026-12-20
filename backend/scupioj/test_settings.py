"""测试配置：不依赖 .env、MySQL、Redis 和 Docker。"""
import os

os.environ['DJANGO_SECRET_KEY'] = 'test-only-secret-key-that-is-long-enough-for-hs256'
os.environ['FIELD_ENCRYPTION_KEYS'] = 'dGVzdC1vbmx5LWZpZWxkLWVuY3J5cHRpb24ta2V5ISE='
os.environ['DJANGO_DEBUG'] = 'false'
os.environ['DJANGO_ALLOWED_HOSTS'] = 'testserver'

from .settings import *  # noqa: E402,F401,F403

DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = False
