"""
ACT Centralized Research Management System (ACT-RMS)
Settings module — Production-ready configuration
"""

import os
from pathlib import Path
from decouple import config, Csv

# ---------------------------------------------------------------------------
# Base Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Security
# ---------------------------------------------------------------------------
SECRET_KEY = config("SECRET_KEY", default="django-insecure-change-this-in-production-12345!@#$%")
DEBUG = config("DEBUG", default=True, cast=bool)
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="localhost,127.0.0.1", cast=Csv())

# ---------------------------------------------------------------------------
# Application Definition
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # Third-party
    "crispy_forms",
    "crispy_bootstrap5",
    "widget_tweaks",
    "django_filters",
    "django_extensions",
    # Local apps
    "accounts.apps.AccountsConfig",
    "repository.apps.RepositoryConfig",
    "plagiarism.apps.PlagiarismConfig",
    "dashboard.apps.DashboardConfig",
    "notifications.apps.NotificationsConfig",
    "proposals.apps.ProposalConfig",
    "defense.apps.DefenseConfig",
    "progress.apps.ProgressConfig",
    "analytics.apps.AnalyticsConfig",
    "deadlines.apps.DeadlinesConfig",
    "topics.apps.TopicsConfig",
    "corrections.apps.CorrectionsConfig",
    "chapters.apps.ChaptersConfig", 
    "dept_admin.apps.DeptAdminConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "accounts.middleware.ActivityLogMiddleware",
]

ROOT_URLCONF = "thesis_repo.urls"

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
                "repository.context_processors.global_stats",
            ],
        },
    },
]

WSGI_APPLICATION = "thesis_repo.wsgi.application"

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": config("DB_ENGINE", default="django.db.backends.sqlite3"),
        "NAME": config("DB_NAME", default=str(BASE_DIR / "db.sqlite3")),
        "USER": config("DB_USER", default=""),
        "PASSWORD": config("DB_PASSWORD", default=""),
        "HOST": config("DB_HOST", default=""),
        "PORT": config("DB_PORT", default=""),
    }
}

# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "dashboard:home"
LOGOUT_REDIRECT_URL = "accounts:login"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---------------------------------------------------------------------------
# Internationalization
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Addis_Ababa"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Static & Media Files
# ---------------------------------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# ---------------------------------------------------------------------------
# File Upload Security
# ---------------------------------------------------------------------------
FILE_UPLOAD_MAX_MEMORY_SIZE = 52428800        # 50 MB
DATA_UPLOAD_MAX_MEMORY_SIZE = 52428800        # 50 MB
THESIS_ALLOWED_EXTENSIONS = [".pdf", ".docx"]
THESIS_MAX_FILE_SIZE_MB = 50
MEDIA_PRIVATE_ROOT = BASE_DIR / "media" / "thesis_files"

# ---------------------------------------------------------------------------
# Crispy Forms
# ---------------------------------------------------------------------------
CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"
CRISPY_TEMPLATE_PACK = "bootstrap5"

# ---------------------------------------------------------------------------
# Email Configuration (SMTP)
# ---------------------------------------------------------------------------
EMAIL_BACKEND = config("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = config("EMAIL_HOST", default="smtp.gmail.com")
EMAIL_PORT = config("EMAIL_PORT", default=587, cast=int)
EMAIL_USE_TLS = config("EMAIL_USE_TLS", default=True, cast=bool)
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD", default="")
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL", default="ACT Research System <noreply@act.edu.et>")

# ---------------------------------------------------------------------------
# Email Verification
# ---------------------------------------------------------------------------
EMAIL_VERIFICATION_REQUIRED = True
EMAIL_VERIFICATION_EXPIRY_HOURS = 24

# ---------------------------------------------------------------------------
# Notification Settings
# ---------------------------------------------------------------------------
NOTIFICATION_REMINDER_DAYS = [7, 3, 1]

# ---------------------------------------------------------------------------
# Frontend URL (used in emails / notification links)
# ---------------------------------------------------------------------------
FRONTEND_URL = config("FRONTEND_URL", default="http://127.0.0.1:8000")

# ---------------------------------------------------------------------------
# Plagiarism Detection Settings
# ---------------------------------------------------------------------------
PLAGIARISM_THRESHOLD = config("PLAGIARISM_THRESHOLD", default=30, cast=int)     # percent
PLAGIARISM_NGRAM_SIZE = 5
PLAGIARISM_AUTO_FLAG = True       # Auto-flag if threshold exceeded

# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------
THESIS_PER_PAGE = 12
LOGS_PER_PAGE = 50

# ---------------------------------------------------------------------------
# Security Headers (Production)
# ---------------------------------------------------------------------------
if not DEBUG:
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"