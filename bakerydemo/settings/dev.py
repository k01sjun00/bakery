from .base import *  # noqa: F403, F401

DEBUG = True

EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# BASE_URL required for notification emails
BASE_URL = 'http://localhost:8000'

ALLOWED_HOSTS = ['*']

# django-debug-toolbar는 개발 환경에서만 켠다 (운영에 /__debug__/ 가 노출되지 않도록).
# 툴바 화면을 실제로 보려면 INTERNAL_IPS = ['127.0.0.1'] 를 추가한다.
INSTALLED_APPS = INSTALLED_APPS + ['debug_toolbar']  # noqa: F405
MIDDLEWARE = ['debug_toolbar.middleware.DebugToolbarMiddleware'] + MIDDLEWARE  # noqa: F405
