import os
from pathlib import Path
from datetime import timedelta

BASE_DIR = Path(__file__).resolve().parent.parent


def _cargar_env(path: Path) -> None:
    """Carga un archivo .env (KEY=VALUE) hacia os.environ sin dependencias externas.

    - No sobreescribe variables ya presentes en el entorno (docker-compose gana).
    - Ignora líneas vacías y comentarios iniciados con '#'.
    - Soporta valores entre comillas simples o dobles.
    """
    if not path.exists():
        return
    try:
        with path.open('r', encoding='utf-8') as fh:
            for linea in fh:
                linea = linea.strip()
                if not linea or linea.startswith('#') or '=' not in linea:
                    continue
                clave, valor = linea.split('=', 1)
                clave = clave.strip()
                valor = valor.strip().strip('"').strip("'")
                if clave:
                    os.environ.setdefault(clave, valor)
    except OSError:
        pass


_cargar_env(BASE_DIR / '.env')

# Modo desarrollo por defecto. En producción: DJANGO_DEBUG=False.
DEBUG = os.getenv('DJANGO_DEBUG', 'True').lower() in ('true', '1', 'yes')

# La clave se define en el entorno (backend/.env o variable DJANGO_SECRET_KEY).
# Solo en DEBUG se usa una clave de desarrollo NO secreta para que el proyecto
# arranque recién clonado; fuera de DEBUG es obligatoria.
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', '').strip()
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError('Falta DJANGO_SECRET_KEY: es obligatoria cuando DJANGO_DEBUG=False.')
    SECRET_KEY = 'django-insecure-solo-desarrollo-local-no-usar-en-produccion'

ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Third party apps
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    
    # Local apps
    'inventario',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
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

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('DB_NAME', 'clinica_maro_db'),
        'USER': os.environ.get('DB_USER', 'maro_admin'),
        'PASSWORD': os.environ.get('DB_PASSWORD', 'maro_secure_password'),
        'HOST': os.environ.get('DB_HOST', 'db'),
        'PORT': os.environ.get('DB_PORT', '5432'),
    }
}

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    # Rate limiting para los endpoints de recuperación de contraseña
    'DEFAULT_THROTTLE_RATES': {
        'recuperar_solicitar': '5/hour',
        'recuperar_verificar': '10/hour',
    },
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=8),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),
    'ROTATE_REFRESH_TOKENS': False,
    'BLACKLIST_AFTER_ROTATION': False,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Configuración SMTP para envío de correos (Gmail + App Password).
# Las credenciales viven EXCLUSIVAMENTE en backend/.env, montado en /app/.env
# y cargado por _cargar_env() al inicio de este archivo.
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = os.getenv('EMAIL_HOST', 'smtp.gmail.com').strip()
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', 'True').lower() in ('true', '1', 'yes')
EMAIL_USE_SSL = os.getenv('EMAIL_USE_SSL', 'False').lower() in ('true', '1', 'yes')
# TLS (587 + STARTTLS) y SSL (465) son mutuamente excluyentes: si ambos son
# True, Django lanza ValueError recién al enviar el primer correo.
if EMAIL_USE_SSL:
    EMAIL_USE_TLS = False
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '').strip()
# Google muestra la App Password con espacios; se limpian de forma defensiva.
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '').replace(' ', '').strip()
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', EMAIL_HOST_USER).strip()
SERVER_EMAIL = DEFAULT_FROM_EMAIL
EMAIL_TIMEOUT = int(os.getenv('EMAIL_TIMEOUT', '20'))

# En desarrollo, si aún no existe backend/.env o faltan credenciales, se cae al
# backend de consola: el OTP se imprime en `docker compose logs backend` en
# lugar de romper el login MFA o el flujo de recuperación de contraseña.
if DEBUG and (not EMAIL_HOST_USER or not EMAIL_HOST_PASSWORD):
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Configuración de CORS
CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = True

LANGUAGE_CODE = 'es-cl'
TIME_ZONE = 'America/Santiago'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
