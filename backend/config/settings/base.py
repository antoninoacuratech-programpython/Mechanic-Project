"""Definições comuns a todos os ambientes.

Valores sensíveis e dependentes do ambiente vêm SEMPRE de variáveis de
ambiente. Ver `backend/.env.example`.
"""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
# Em desenvolvimento local lê backend/.env, se existir. Em Docker as
# variáveis chegam pelo ambiente e o ficheiro é opcional.
environ.Env.read_env(BASE_DIR / ".env", overwrite=False)

# --- Núcleo -----------------------------------------------------------------

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]
THIRD_PARTY_APPS = [
    "rest_framework",
    "drf_spectacular",
    "corsheaders",
    "rest_framework_simplejwt.token_blacklist",
]
# Aplicações de domínio: adicionadas apenas quando a respectiva fase começa.
LOCAL_APPS = [
    "apps.core",
    "apps.accounts",
    "apps.customers",
    "apps.vehicles",
    "apps.mechanics",
    "apps.appointments",
    "apps.files",
    "apps.diagnostics",
    "apps.service_orders",
    "apps.inventory",
    "apps.purchasing",
    "apps.billing",
    "apps.hr",
    "apps.reports",
    "apps.dashboard",
    "apps.demo",
]

# Utilizador próprio (login por e-mail, UUID). Tem de existir antes da primeira
# migration de `auth`.
AUTH_USER_MODEL = "accounts.User"
INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "apps.core.middleware.RequestIdMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "apps.core.middleware.MaxBodySizeMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# --- Base de dados ----------------------------------------------------------

DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["ATOMIC_REQUESTS"] = False
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DATABASE_CONN_MAX_AGE", default=60)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
if DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3":
    # Desenvolvimento local com SQLite (DATABASE_URL=sqlite:///db.sqlite3): sem
    # latência de rede. WAL permite leituras enquanto há uma escrita em curso;
    # IMMEDIATE evita "database is locked" em transacções concorrentes.
    # Caminho relativo é sempre relativo a backend/, seja qual for a pasta de arranque.
    DATABASES["default"]["NAME"] = str(BASE_DIR / DATABASES["default"]["NAME"])
    DATABASES["default"]["CONN_HEALTH_CHECKS"] = False
    DATABASES["default"].setdefault("OPTIONS", {}).update(
        {
            "timeout": 20,
            "transaction_mode": "IMMEDIATE",
            "init_command": (
                "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA foreign_keys=ON;"
            ),
        }
    )
else:
    # Sem este limite, o libpq pode ficar bloqueado indefinidamente quando a BD
    # não responde, pendurando pedidos e a verificação de saúde.
    DATABASES["default"].setdefault("OPTIONS", {})["connect_timeout"] = env.int(
        "DATABASE_CONNECT_TIMEOUT", default=5
    )
    # Ligação por pooler (PgBouncer em modo transacção, ex.: Neon "-pooler"): os
    # cursores do lado do servidor não sobrevivem entre transacções.
    if "pooler" in (DATABASES["default"].get("HOST") or ""):
        DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True

# Chaves primárias UUID são declaradas explicitamente nos modelos
# abstractos de `core`. Este valor aplica-se só a modelos de terceiros.
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Cache / Redis ----------------------------------------------------------

# Em desenvolvimento local sem Docker o Redis é opcional (REDIS_URL
# vazio). Nesse caso a cache é em memória e as tarefas Celery correm na hora.
# Em produção o Redis é obrigatório (validado em prod.py).
REDIS_URL = env("REDIS_URL", default="")
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
            "KEY_PREFIX": "mecanicapro",
        }
    }
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# --- Segurança --------------------------------------------------------------

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CORS_ALLOW_CREDENTIALS = True  # Cookie de refresh na Web

# --- Internacionalização ----------------------------------------------------

LANGUAGE_CODE = "pt"
TIME_ZONE = "Africa/Luanda"
USE_I18N = True
USE_TZ = True  # armazenamento sempre em UTC

# --- Ficheiros --------------------------------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "static"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
# Build Web do Expo (`expo export`) servido pelo próprio Django, na mesma origem da
# API (o cookie de refresh é SameSite=Strict). Vazio = não servir (desenvolvimento).
FRONTEND_DIST = env("FRONTEND_DIST", default="")
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
# Tecto do corpo do pedido, verificado antes da leitura (ficheiro de 10 MB + campos).
MAX_REQUEST_BODY_BYTES = 12 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 2000

# --- Django REST Framework --------------------------------------------------

REST_FRAMEWORK = {
    # Negar por omissão. Endpoints públicos declaram
    # AllowAny explicitamente.
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.UserJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    # A API só aceita JSON (excepto uploads, que declaram multipart): os testes também.
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    # Limites por âmbito para endpoints públicos sensíveis.
    "DEFAULT_THROTTLE_RATES": {
        "password_reset": "5/hour",
        "login": "10/min",  # por IP, além do bloqueio por conta
        "refresh": "30/min",
        "upload": "30/min",
    },
    "NUM_PROXIES": env.int("TRUSTED_PROXY_COUNT", default=0),
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": [
        "rest_framework.filters.SearchFilter",
        "apps.core.filters.SafeOrderingFilter",
    ],
    "UNAUTHENTICATED_USER": None,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "SysMach API",
    "DESCRIPTION": "API do Sistema Inteligente de Gestão de Oficinas Mecânicas.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": r"/api/v[0-9]+",
    "COMPONENT_SPLIT_REQUEST": True,
    # Nomes explícitos para enumerações com o mesmo nome de campo ("status").
    "ENUM_NAME_OVERRIDES": {
        "AppointmentStatusEnum": "apps.appointments.models.AppointmentStatus",
        "DiagnosticStatusEnum": "apps.diagnostics.models.DiagnosticStatus",
        "QuoteStatusEnum": "apps.service_orders.models.QuoteStatus",
        "ServiceOrderStatusEnum": "apps.service_orders.models.OrderStatus",
        "TaskStatusEnum": "apps.service_orders.models.TaskStatus",
        "PriorityEnum": "apps.service_orders.models.Priority",
        "PanelValueKindEnum": ["count", "money"],
        "ItemTypeEnum": "apps.service_orders.models.ItemType",
        "DecisionChannelEnum": "apps.service_orders.models.DecisionChannel",
        "MovementTypeEnum": "apps.inventory.models.MovementType",
        "UnitEnum": "apps.inventory.models.Unit",
        "ToolConditionEnum": "apps.inventory.models.ToolCondition",
        "CountStatusEnum": "apps.inventory.models.CountStatus",
        "InspectionConditionEnum": "apps.diagnostics.models.Condition",
        "ComponentStatusEnum": "apps.core.health.COMPONENT_STATUSES",
        "ReadinessStatusEnum": ["ok", "unavailable"],
        "RoleEnum": "apps.accounts.models.Role",
        "PartRequestStatusEnum": "apps.service_orders.models.PartRequestStatus",
        "PurchaseStatusEnum": "apps.purchasing.models.PurchaseStatus",
        "InvoiceStatusEnum": "apps.billing.models.InvoiceStatus",
        "PaymentMethodEnum": "apps.billing.models.PaymentMethod",
    },
    # Em produção o acesso ao schema exige utilizador staff (sobreposto em prod.py).
    "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny"],
}

# --- JWT ------------------------------

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env.int("JWT_ACCESS_MINUTES", default=15)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env.int("JWT_REFRESH_DAYS", default=7)),
    # A rotação e a blacklist são aplicadas explicitamente em accounts.services.
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": env("JWT_SIGNING_KEY", default=SECRET_KEY),
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}
# Refresh mais longo no mobile (o token fica no armazenamento seguro do aparelho).
JWT_REFRESH_DAYS_MOBILE = env.int("JWT_REFRESH_DAYS_MOBILE", default=30)

# Cookie do refresh token na Web.
AUTH_REFRESH_COOKIE_NAME = "mp_refresh"
AUTH_REFRESH_COOKIE_PATH = "/api/v1/auth/"
AUTH_REFRESH_COOKIE_SECURE = env.bool("AUTH_REFRESH_COOKIE_SECURE", default=True)
AUTH_REFRESH_COOKIE_SAMESITE = "Strict"

# Bloqueio de login e tokens de e-mail.
LOGIN_MAX_FAILURES = 5  # por (e-mail, IP)
LOGIN_MAX_FAILURES_PER_ACCOUNT = 20  # por e-mail, de qualquer IP
LOGIN_LOCKOUT_SECONDS = 15 * 60
# Proxies de confiança à frente do Django (Nginx = 1). 0 = ignorar X-Forwarded-For.
TRUSTED_PROXY_COUNT = env.int("TRUSTED_PROXY_COUNT", default=0)
PASSWORD_RESET_TIMEOUT = 30 * 60  # gerador de tokens do Django

# Endereço da aplicação Web, usado nos links dos e-mails (convites, recuperação).
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:8081").rstrip("/")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="SysMach <no-reply@localhost>")

# --- Celery -----------------------------------------------------------------

CELERY_BROKER_URL = env("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_RESULT_BACKEND = None
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
# Sem broker (modo local sem Redis) ou sem worker (ex.: plano gratuito do Render):
# as tarefas executam no próprio pedido.
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=not CELERY_BROKER_URL)

# --- Logs -------------------------------------------------------------------

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"request_id": {"()": "apps.core.middleware.RequestIdLogFilter"}},
    "formatters": {
        "default": {
            "format": "%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "default",
            "filters": ["request_id"],
        },
    },
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}
