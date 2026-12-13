"""EventFlow backend settings. Everything that differs between machines comes from the environment (ПР 14)."""
import os
import sys
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

from .env import database_config, env_bool, env_int, env_list

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR.parent / 'eventflow'

# One .env in the repository root serves both Django and docker compose.
# Variables already set in the environment win (e.g. inside the container).
load_dotenv(BASE_DIR.parent / '.env')
ENV = os.environ

# DEBUG is off unless the environment turns it on: a forgotten variable must never publish a debug site.
DEBUG = env_bool(ENV, 'DJANGO_DEBUG', False)
RUNNING_TESTS = len(sys.argv) > 1 and sys.argv[1] == 'test'
DEV_KEY = 'dev-insecure-change-me'  # only for DEBUG=1 and the test runner; JWTs are signed with SECRET_KEY
SECRET_KEY = ENV.get('DJANGO_SECRET_KEY', '').strip()  # an empty value in .env counts as unset
if not SECRET_KEY:
    if not (DEBUG or RUNNING_TESTS):
        raise ImproperlyConfigured('Set DJANGO_SECRET_KEY (or DJANGO_DEBUG=1 for local development). See .env.example')
    SECRET_KEY = DEV_KEY

ALLOWED_HOSTS = env_list(ENV, 'DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1')
CSRF_TRUSTED_ORIGINS = env_list(ENV, 'DJANGO_CSRF_TRUSTED_ORIGINS')
if env_bool(ENV, 'DJANGO_BEHIND_HTTPS_PROXY', False):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework_simplejwt',
    'django_filters',
    'events',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',  # serves collected static files (admin) in the container
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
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

WSGI_APPLICATION = 'config.wsgi.application'

DATABASES = {'default': database_config(ENV, BASE_DIR)}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'ru'
TIME_ZONE = 'Asia/Almaty'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Secure cookies need HTTPS. The local Docker demo runs on plain http, so it turns this off explicitly.
SECURE_COOKIES = env_bool(ENV, 'DJANGO_SECURE_COOKIES', not DEBUG)
SESSION_COOKIE_SECURE = SECURE_COOKIES
CSRF_COOKIE_SECURE = SECURE_COOKIES
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_HTTPONLY = False  # the SPA reads csrftoken and sends it as X-CSRFToken
CSRF_FAILURE_VIEW = 'events.errors.csrf_failure'  # JSON instead of Django's HTML page

REST_FRAMEWORK = {
    # JWT first: an anonymous request then gets 401 with "WWW-Authenticate: Bearer" (ПР 11).
    # Sessions stay for the website, which runs on the same origin.
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticatedOrReadOnly'],
    'DEFAULT_FILTER_BACKENDS': ['django_filters.rest_framework.DjangoFilterBackend'],
    'DEFAULT_PAGINATION_CLASS': 'events.pagination.StandardPagination',
    'PAGE_SIZE': 5,
    'DEFAULT_PARSER_CLASSES': ['rest_framework.parsers.JSONParser'],
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer']
    + (['rest_framework.renderers.BrowsableAPIRenderer'] if DEBUG else []),
    'EXCEPTION_HANDLER': 'events.errors.exception_handler',
    # Counted per process (local memory cache): with several gunicorn workers the real limit is that many times higher.
    'DEFAULT_THROTTLE_RATES': {'auth': '20/min', 'orders': '30/min'},
    # Behind a reverse proxy, set this to the number of proxies. 0 = use REMOTE_ADDR, ignore X-Forwarded-For.
    'NUM_PROXIES': env_int(ENV, 'DJANGO_NUM_PROXIES', 0),
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=env_int(ENV, 'JWT_ACCESS_MINUTES', 30)),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=env_int(ENV, 'JWT_REFRESH_DAYS', 1)),
    'AUTH_HEADER_TYPES': ('Bearer',),
    'UPDATE_LAST_LOGIN': True,
}
