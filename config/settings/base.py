
import os
from pathlib import Path

from dotenv import load_dotenv

from apps import accounts

BASE_DIR = Path(__file__).resolve().parent.parent.parent

load_dotenv(BASE_DIR / ".env")


# Security
SECRET_KEY = os.getenv("APP_SECRET_KEY", "unsafe-development-key")
DEBUG = True

# توکن API قدیمی چت‌بات (GET/POST /api/agent/tickets/) — در حالت ادغامی لازم نیست
# و فقط اگر تنظیم شود آن API پاسخ می‌دهد (پیش‌فرض: خاموش)
AGENT_API_TOKEN = os.getenv("AGENT_API_TOKEN", "")

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "APP_ALLOWED_HOSTS",
        "127.0.0.1,localhost"
    ).split(",")
    if host.strip()
]

AUTH_USER_MODEL = "accounts.User"
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "django_filters",
]

LOCAL_APPS = [
    "apps.accounts.apps.AccountsConfig",
    "apps.tickets.apps.TicketsConfig",
    "apps.support.apps.SupportConfig",
    "apps.dashboard.apps.DashboardConfig",
    "apps.ai_agent.apps.AiAgentConfig",
    "apps.agent.apps.AgentConfig",  # دستیار پشتیبانی FleetVision (ادغام‌شده)
    "apps.notifications.apps.NotificationsConfig",
]

INSTALLED_APPS = (
    DJANGO_APPS
    + THIRD_PARTY_APPS
    + LOCAL_APPS
)


# Middleware
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


ROOT_URLCONF = "config.urls"

WSGI_APPLICATION = "config.wsgi.application"

ASGI_APPLICATION = "config.asgi.application"


# Templates
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]


# Database — پیش‌فرض: SQLite (اجرای فوری بدون نصب چیز اضافه)
# برای پروداکشن در .env مقدار DB_ENGINE را postgres بگذارید.
DB_ENGINE = os.getenv("DB_ENGINE", "django.db.backends.sqlite3")

if DB_ENGINE.endswith("sqlite3"):
    DATABASES = {
        "default": {
            "ENGINE": DB_ENGINE,
            "NAME": str(BASE_DIR / os.getenv("DB_NAME", "db.sqlite3")),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": DB_ENGINE,
            "NAME": os.getenv("DB_NAME", "farabin_db"),
            "USER": os.getenv("DB_USER", "farabin_user"),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "127.0.0.1"),
            "PORT": os.getenv("DB_PORT", "5432"),
            "CONN_MAX_AGE": 60,
            "CONN_HEALTH_CHECKS": True,
        }
    }


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Language and timezone
LANGUAGE_CODE = "fa"

TIME_ZONE = "Asia/Tehran"

USE_I18N = True

USE_TZ = True


# Static files
STATIC_URL = "/static/"

STATIC_ROOT = BASE_DIR / "staticfiles"

STATICFILES_DIRS = [
    BASE_DIR / "static",
]


# Media files
MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"


# Default primary key
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Authentication
LOGIN_URL = "/accounts/login/"

LOGIN_REDIRECT_URL = "/dashboard/"

LOGOUT_REDIRECT_URL = "/accounts/login/"


# Session
SESSION_COOKIE_HTTPONLY = True

CSRF_COOKIE_HTTPONLY = False

SESSION_COOKIE_AGE = 60 * 60 * 8

SESSION_SAVE_EVERY_REQUEST = True


# --- دستیار پشتیبانی FleetVision (ادغام‌شده) ---
# شماره و ساعت پشتیبانی انسانی — در فلو «تماس» ایجنت استفاده می‌شود
SUPPORT_PHONE = os.getenv("SUPPORT_PHONE", "021-XXXXXXXX")
SUPPORT_HOURS = os.getenv("SUPPORT_HOURS", "شنبه تا پنجشنبه، ۹ تا ۱۷")
