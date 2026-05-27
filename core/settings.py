import os
from pathlib import Path
import cloudinary
import cloudinary.api
import cloudinary.uploader
import dj_database_url
from dotenv import load_dotenv

load_dotenv()  # loads variables from .env

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ.get(
    'SECRET_KEY', 'django-insecure-fallback-key-for-dev-only'
)

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.environ.get('DEBUG', 'False') == 'True'

# Allow all hosts temporarily – replace with your domain later
ALLOWED_HOSTS = ['*']

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'main',  # your app
    'cloudinary_storage',
    'cloudinary',
    'django_user_agents',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'csp.middleware.CSPMiddleware',  # <-- Added here (Executes early to protect down-stream views)
    'main.middleware.RealIpMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'django_user_agents.middleware.UserAgentMiddleware',
]

ROOT_URLCONF = 'core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'main.context_processors.device_type',
            ],
        },
    },
]

WSGI_APPLICATION = 'core.wsgi.application'

# ------------------------------------------------------------------
# DATABASE CONFIGURATION (TEMPORARILY POINTING TO PRODUCTION)
# ------------------------------------------------------------------
# We are overriding your local config for a brief moment to push data.
# DO NOT commit or push this version of settings.py to GitHub!

DATABASES = {
    'default': dj_database_url.parse(
        'postgresql://oln4peace_db_user:TtZq0DMJIp32967BlkHKtgZWxH1vSWH8@dpg-d7u83prbc2fs73f74qug-a.frankfurt-postgres.render.com/oln4peace_db'
    )
}

# Original logic commented out below:
# if os.environ.get('DATABASE_URL'):
#     DATABASES = {
#         'default': dj_database_url.config(conn_max_age=600)
#     }
# else:
#     # Local PostgreSQL
#     DATABASES = {
#         'default': {
#             'ENGINE': 'django.db.backends.postgresql',
#             'NAME': os.environ.get('LOCAL_DB_NAME', 'oln4peace_db'),
#             'USER': os.environ.get('LOCAL_DB_USER', 'postgres'),
#             'PASSWORD': os.environ.get('LOCAL_DB_PASSWORD', ''),
#             'HOST': os.environ.get('LOCAL_DB_HOST', '127.0.0.1'),
#             'PORT': os.environ.get('LOCAL_DB_PORT', '5432'),
#         }
#     }

# ------------------------------------------------------------------
# Internationalization
# ------------------------------------------------------------------
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# ------------------------------------------------------------------
# Static and media files
# ------------------------------------------------------------------
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATICFILES_STORAGE = (
    'whitenoise.storage.CompressedManifestStaticFilesStorage'
)

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ------------------------------------------------------------------
# Cloudinary Configuration
# ------------------------------------------------------------------
CLOUDINARY_STORAGE = {
    'CLOUD_NAME': os.environ.get('CLOUDINARY_CLOUD_NAME'),
    'API_KEY': os.environ.get('CLOUDINARY_API_KEY'),
    'API_SECRET': os.environ.get('CLOUDINARY_API_SECRET'),
}

cloudinary.config(
    cloud_name=os.environ.get('CLOUDINARY_CLOUD_NAME'),
    api_key=os.environ.get('CLOUDINARY_API_KEY'),
    api_secret=os.environ.get('CLOUDINARY_API_SECRET'),
)

# ------------------------------------------------------------------
# RENDER PROXY CONFIGURATION
# ------------------------------------------------------------------
# Tells Django to trust the secure proxy header from Render
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = True
USE_X_FORWARDED_PORT = True

# ====================== CACHE CONFIGURATION (Fixed) ======================
REDIS_URL = os.getenv('REDIS_URL')

if REDIS_URL:
    # Production (Render) - Use Redis
    CACHES = {
        'default': {
            'BACKEND': 'django_redis.cache.RedisCache',
            'LOCATION': REDIS_URL,
            'OPTIONS': {
                'CLIENT_CLASS': 'django_redis.client.DefaultClient',
                'SOCKET_CONNECT_TIMEOUT': 5,
                'SOCKET_TIMEOUT': 5,
                'IGNORE_EXCEPTIONS': True,
            },
        }
    }
else:
    # Local Development - Use simple cache
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        }
    }

RATELIMIT_CACHE = 'default'

# ------------------------------------------------------------------
if not DEBUG:
    STORAGES = {
        'default': {
            'BACKEND': 'cloudinary_storage.storage.RawMediaCloudinaryStorage',
        },
        'staticfiles': {
            'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
        },
    }
    MEDIA_URL = '/media/'
else:
    MEDIA_URL = '/media/'
    MEDIA_ROOT = BASE_DIR / 'media'


# ==================================================================
# SECURITY HARDENING & CSP CONFIGURATION (Fixes OWASP ZAP Flags)
# ==================================================================

# 1. Content Security Policy Directives
CSP_DEFAULT_SRC = ("'self'",)
CSP_STYLE_SRC = ("'self'", "'unsafe-inline'", 'https://fonts.googleapis.com')
CSP_SCRIPT_SRC = ("'self'",)
CSP_FONT_SRC = ("'self'", 'https://fonts.gstatic.com')

# Explicitly white-listing Cloudinary CDN so your dynamic media files aren't blocked
CSP_IMG_SRC = ("'self'", 'data:', 'https://res.cloudinary.com')

# Safety Net: Set to True so you can test changes in browser dev tools without breaking anything.
# Switch to False to actively block vulnerabilities once you confirm everything runs smoothly.
CSP_REPORT_ONLY = True

# 2. Production Server Hardening Settings
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_HSTS_SECONDS = 31536000  # Enforces HTTPS browser-side for 1 year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True