"""Django 配置。所有随环境变化的值和密钥都来自环境变量或 backend/.env，见 .env.example。"""

import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from corsheaders.defaults import default_headers
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def env_required(name):
    value = os.environ.get(name, '').strip()
    if not value:
        raise ImproperlyConfigured(f'缺少环境变量 {name}，请参考 backend/.env.example')
    return value


def env_list(name, default=''):
    return [item.strip() for item in os.environ.get(name, default).split(',') if item.strip()]


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in ('1', 'true', 'yes', 'on')


SECRET_KEY = env_required('DJANGO_SECRET_KEY')
FIELD_ENCRYPTION_KEYS = [key.strip() for key in env_required('FIELD_ENCRYPTION_KEYS').split(',') if key.strip()]
DEBUG = env_bool('DJANGO_DEBUG')
ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS', '127.0.0.1,localhost')

INSTALLED_APPS = [
    'corsheaders',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework_simplejwt.token_blacklist',
    'user',
    'course',
    'assignment',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',  # 放在 CommonMiddleware 之前
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',  # 只影响 /admin/，API 使用 JWT 请求头
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'scupioj.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'scupioj.wsgi.application'

if os.environ.get('DB_ENGINE', 'mysql') == 'sqlite':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / os.environ.get('DB_NAME', 'db.sqlite3'),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': os.environ.get('DB_NAME', 'scupioj'),
            'USER': os.environ.get('DB_USER', 'scupioj'),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': os.environ.get('DB_HOST', '127.0.0.1'),
            'PORT': os.environ.get('DB_PORT', '3306'),
            'OPTIONS': {'charset': 'utf8mb4'},
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')

# API 只认 JWT。角色每次请求都从数据库读取，修改用户组后立即生效。
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'submit': '20/min',
        'runcode': '30/min',
    },
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=int(os.environ.get('ACCESS_TOKEN_MINUTES', '30'))),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=int(os.environ.get('REFRESH_TOKEN_DAYS', '1'))),
    # 修改密码后，之前签发的 token 全部失效
    'CHECK_REVOKE_TOKEN': True,
}

CORS_ALLOWED_ORIGINS = env_list('CORS_ALLOWED_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000')
# 前端的每个请求都带有 X-Request-Id，不放行的话浏览器会拦截所有请求
CORS_ALLOW_HEADERS = (*default_headers, 'x-request-id')

# 判题和 AI 评审分两个队列，较慢的 AI 请求不会占住判题 worker
CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL', 'redis://127.0.0.1:6379/0')
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_DEFAULT_QUEUE = 'judge'
CELERY_TASK_ROUTES = {'assignment.tasks.review_submission': {'queue': 'ai'}}
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BROKER_TRANSPORT_OPTIONS = {'socket_connect_timeout': 3, 'socket_timeout': 10}
CELERY_TIMEZONE = TIME_ZONE

SANDBOX_IMAGE = os.environ.get('SANDBOX_IMAGE', 'scupioj-sandbox')

# 学生“预运行”时可以自己填写限制，这里是上限
RUNCODE_MAX_TIME_MS = 10_000
RUNCODE_MAX_MEMORY_KB = 262_144

# 各平台都使用 OpenAI 兼容的 /chat/completions 接口。
# params 只写该平台确实接受的参数：推理类模型不接受 temperature。
AI_PLATFORMS = {
    'ChatGPT': {'base_url': 'https://api.openai.com/v1', 'model': 'o3', 'params': {}},
    'DeepSeek': {'base_url': 'https://api.deepseek.com/v1', 'model': 'deepseek-reasoner', 'params': {}},
    'Gemini': {
        'base_url': 'https://generativelanguage.googleapis.com/v1beta/openai',
        'model': 'gemini-2.5-pro',
        'params': {},
    },
    'Claude': {'base_url': 'https://api.anthropic.com/v1', 'model': 'claude-opus-5-5', 'params': {}},
    'Grok': {'base_url': 'https://api.x.ai/v1', 'model': 'grok-3-latest', 'params': {'temperature': 0}},
    'Doubao': {
        'base_url': 'https://ark.cn-beijing.volces.com/api/v3',
        'model': 'doubao-seed-1.6-thinking',
        'params': {},
    },
    'KIMI': {'base_url': 'https://api.moonshot.cn/v1', 'model': 'moonshot-v1-128k', 'params': {'temperature': 0}},
    'Qwen': {
        'base_url': 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        'model': 'qwen-max-latest',
        'params': {'temperature': 0},
    },
    'Hunyuan': {
        'base_url': 'https://api.hunyuan.cloud.tencent.com/v1',
        'model': 'hunyuan-turbo',
        'params': {'temperature': 0},
    },
}
for _name, _platform in AI_PLATFORMS.items():
    _platform['model'] = os.environ.get(f'AI_MODEL_{_name.upper()}', _platform['model'])

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {'plain': {'format': '%(asctime)s %(levelname)s %(name)s %(message)s'}},
    'handlers': {'console': {'class': 'logging.StreamHandler', 'formatter': 'plain'}},
    'root': {'handlers': ['console'], 'level': 'INFO'},
}
