"""Base settings shared by every environment.

Decision references (DEC-nn) point to the requirements document
"Quaderno di Caccia (QdC) — Analisi dei requisiti".
"""

from pathlib import Path

import environ
from django.utils.csp import CSP

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR.parent / ".env", overwrite=False)

SECRET_KEY = env("DJANGO_SECRET_KEY", default="insecure-dev-key-change-me")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

# Public URL of the PWA (same origin as the API in dev and prod, see README).
FRONTEND_URL = env("QDC_FRONTEND_URL", default="http://localhost:5173")

INSTALLED_APPS = [
    # The admin also for the technical administrators appointed in the app (DEC-166).
    "apps.accounts.config_amministrazione.AmministrazioneConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Authentication (DEC-21, DEC-22): email, login by code, passkeys, Google, Apple.
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "allauth.socialaccount.providers.apple",
    "allauth.mfa",
    "allauth.headless",
    # Security and audit trail.
    "axes",
    "auditlog",
    # QdC apps.
    "apps.core",
    "apps.accounts",
    "apps.organizzazione",
    "apps.anagrafica",
    "apps.importazione",
    "apps.permessi",
    "apps.dispositivi",
    "apps.sanitaria",
    "apps.diritti",
    "apps.iscrizioni",
    "apps.quote",
    "apps.cassa",
    "apps.eventi",
    "apps.buonacaccia",
    "apps.impersonazione",
    "apps.progressione",
    "apps.note",
    "apps.fascicolo",
    "apps.archivio",
    "apps.bacheca",
    "apps.documenti",
    "apps.notifiche",
    "apps.verbali",
    "apps.banca",
    "apps.impostazioni",
    "apps.attesa",
    "apps.tribu",
    "apps.babbonatale",
    "apps.gruppi_google",
    "apps.scoutshop",
    "apps.cerimonie",
    "apps.aggiornamenti",
    "apps.privacy",
]

MIDDLEWARE = [
    # First: the client's address from X-Forwarded-For, for axes and auditlog.
    "apps.core.proxy.IndirizzoClienteMiddleware",
    # Outside the others: also the answers they give by themselves are not kept.
    "apps.core.cache_browser.NienteCacheMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    # Maintenance: only the technical administrators get in (DEC-268). Before the device
    # and impersonation checks: it asks about the real user.
    "apps.impostazioni.manutenzione.ManutenzioneMiddleware",
    "auditlog.middleware.AuditlogMiddleware",
    # Revoked devices are logged out; the offline window is renewed (DEC-97).
    "apps.dispositivi.middleware.DispositivoMiddleware",
    # Acting as another user: after auditlog (the real user stays the author of every
    # change) and after the device check (it applies to the real user's device).
    "apps.impersonazione.middleware.ImpersonazioneMiddleware",
    # Replayed offline writes are answered from storage, never executed twice (DEC-96).
    "apps.core.idempotenza.IdempotenzaMiddleware",
    # Must stay last (django-axes requirement).
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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

DATABASES = {
    "default": env.db("DATABASE_URL", default="postgres://qdc:qdc@localhost:5432/qdc"),
}
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DJANGO_CONN_MAX_AGE", default=60)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"

AUTHENTICATION_BACKENDS = [
    # django-axes must be first.
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
    # Every model permission in the admin to the technical administrators (DEC-166).
    "apps.accounts.amministrazione.PermessiAmministratore",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "it"
TIME_ZONE = "Europe/Rome"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# Uploaded files (BuonaStrada exports, later receipts and profile photos) live outside
# the web root and are served only through permission-checked views.
MEDIA_ROOT = env("QDC_MEDIA_ROOT", default=str(BASE_DIR / "media"))
MEDIA_URL = "/media-non-pubblico/"

# What Django's own pages (the admin) may load. Only reported for now (apps.core.csp); the PWA's
# policy is in frontend/docker/qdc-sicurezza.conf.
SECURE_CSP_REPORT_ONLY = {
    "default-src": [CSP.SELF],
    "style-src": [CSP.SELF, CSP.UNSAFE_INLINE],
    "img-src": [CSP.SELF, "data:", "blob:"],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.SELF],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
    "report-uri": "/api/v1/csp",
}

# --- Sessions (DEC-23: 30-day session on the device) -------------------------------
SESSION_COOKIE_AGE = 60 * 60 * 24 * 30
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# --- django-allauth (DEC-21, DEC-22, DEC-24) ---------------------------------------
ACCOUNT_ADAPTER = "apps.accounts.adapters.AccountAdapter"
SOCIALACCOUNT_ADAPTER = "apps.accounts.adapters.SocialAccountAdapter"
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
# allauth's emails name the site by its host ("localhost:5173"): name the app instead.
ACCOUNT_EMAIL_SUBJECT_PREFIX = "Quaderno di Caccia: "
ACCOUNT_LOGIN_BY_CODE_ENABLED = True
ACCOUNT_LOGOUT_ON_PASSWORD_CHANGE = False
# Every change to the ways in is told to the account's address (accounts/adapters.py).
ACCOUNT_EMAIL_NOTIFICATIONS = True
# Nothing to an address without an account: anyone could make the app write to anybody.
ACCOUNT_EMAIL_UNKNOWN_ACCOUNTS = False

HEADLESS_ONLY = True
# Not "app": its session token skips our middlewares (see config/api.py).
HEADLESS_CLIENTS = ("browser",)
HEADLESS_FRONTEND_URLS = {
    "account_confirm_email": f"{FRONTEND_URL}/account/verifica-email/{{key}}",
    "account_reset_password": f"{FRONTEND_URL}/account/reimposta-password",
    "account_reset_password_from_key": f"{FRONTEND_URL}/account/reimposta-password/{{key}}",
    "account_signup": f"{FRONTEND_URL}/account/registrazione",
    "socialaccount_login_error": f"{FRONTEND_URL}/account/errore-social",
}

MFA_SUPPORTED_TYPES = ["totp", "recovery_codes", "webauthn"]
# The secrets of the authenticator apps are encrypted in the database.
MFA_ADAPTER = "apps.accounts.mfa.MFAAdapter"
MFA_PASSKEY_LOGIN_ENABLED = True
# Sign-up only happens through an invitation (DEC-21): passkeys are added after.
MFA_PASSKEY_SIGNUP_ENABLED = False

SOCIALACCOUNT_EMAIL_AUTHENTICATION = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "APPS": [
            {
                "client_id": env("QDC_GOOGLE_CLIENT_ID", default=""),
                "secret": env("QDC_GOOGLE_SECRET", default=""),
            }
        ],
        "SCOPE": ["email", "profile"],
    },
    "apple": {
        "APPS": [
            {
                "client_id": env("QDC_APPLE_CLIENT_ID", default=""),
                "secret": env("QDC_APPLE_KEY_ID", default=""),
                "key": env("QDC_APPLE_TEAM_ID", default=""),
                "settings": {"certificate_key": env("QDC_APPLE_PRIVATE_KEY", default="")},
            }
        ],
    },
}

# --- django-axes ---------------------------------------------------------------
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = 1  # hours
AXES_LOCKOUT_PARAMETERS = ["ip_address", ["username", "user_agent"]]
AXES_USERNAME_FORM_FIELD = "email"
# The same account whatever the field is called and however the address is written.
AXES_USERNAME_CALLABLE = "apps.core.proxy.account_del_tentativo"
# No personal data in axes' log lines: address and path only.
AXES_CLIENT_STR_CALLABLE = "apps.core.proxy.descrizione_cliente"

# --- Email (Django 6.1 MAILERS; EMAIL_BACKEND is deprecated) ---------------------
# "default" sends through "reale", or to Mailpit while the technical administrator has
# the test mode on (DEC-249, apps/impostazioni/posta.py).
QDC_MAILPIT_SMTP_HOST = env("QDC_MAILPIT_SMTP_HOST", default="localhost")
QDC_MAILPIT_SMTP_PORT = env.int("QDC_MAILPIT_SMTP_PORT", default=1025)
MAILERS = {
    "default": {"BACKEND": "apps.impostazioni.posta.PostaQdC"},
    "reale": {"BACKEND": "django.core.mail.backends.console.EmailBackend"},
    "mailpit": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": QDC_MAILPIT_SMTP_HOST,
            "port": QDC_MAILPIT_SMTP_PORT,
            "use_tls": False,
            "timeout": 10,
        },
    },
}
DEFAULT_FROM_EMAIL = env(
    "DJANGO_DEFAULT_FROM_EMAIL", default="Quaderno di Caccia <noreply@localhost>"
)

# --- QdC -------------------------------------------------------------------------
# Email test mode with Mailpit (DEC-249): login codes and invitations end up there, so on
# a server it must be allowed explicitly by whoever installs it (always in development).
QDC_MAILPIT_CONSENTITO = env.bool("QDC_MAILPIT_CONSENTITO", default=False)
# Emails to many wait in a queue sent a few at a time by the "posta" service (DEC-311,
# `manage.py invia_email_in_coda --continua`); off, everything goes at once.
QDC_EMAIL_IN_CODA = env.bool("QDC_EMAIL_IN_CODA", default=True)
# The service proposing addresses (DEC-360), empty: none, the address is written by hand.
QDC_PHOTON_URL = env("QDC_PHOTON_URL", default="https://photon.komoot.io")
# Mailpit's web interface, reached by Django only (proxy at /mailpit/, MP_WEBROOT=/mailpit).
QDC_MAILPIT_URL = env("QDC_MAILPIT_URL", default="http://localhost:8025")
# Invitation links expire after this many days (DEC-21).
# Reverse proxies in front of gunicorn (written by scripts/configure-prod.sh); 0 = none,
# REMOTE_ADDR is the client (apps.core.proxy).
QDC_PROXY_COUNT = env.int("QDC_PROXY_COUNT", default=0)
QDC_INVITO_VALIDITA_GIORNI = env.int("QDC_INVITO_VALIDITA_GIORNI", default=14)
# Updating the server from the administration (DEC-446): the folder shared with the host,
# where an unit of systemd picks the request up, and the repository whose releases count.
QDC_AGGIORNAMENTI_DIR = env("QDC_AGGIORNAMENTI_DIR", default=str(BASE_DIR / "aggiornamenti"))
QDC_REPOSITORY = env("QDC_REPOSITORY", default="AGESCI-Avellino-1/quaderno-di-caccia")
# A device that does not reach the server for this many days deletes its offline data
# by itself (DEC-97). Camps last up to 12 days (DEC-94).
QDC_OFFLINE_GIORNI = env.int("QDC_OFFLINE_GIORNI", default=14)
# Days after which a closed banner suggesting to install the app may show again (DEC-283).
QDC_BANNER_INSTALLAZIONE_GIORNI = env.int("QDC_BANNER_INSTALLAZIONE_GIORNI", default=14)
# The group's shared Drive for the archives (DEC-196, DEC-212): the path of the service
# account's JSON key and the id of the folder. Empty: archiving is not available.
QDC_DRIVE_CREDENZIALI = env("QDC_DRIVE_CREDENZIALI", default="")
QDC_DRIVE_CARTELLA = env("QDC_DRIVE_CARTELLA", default="")
# Mailing lists as Google Groups (DEC-558): empty, the Drive's service account.
QDC_GRUPPI_CREDENZIALI = env("QDC_GRUPPI_CREDENZIALI", default="")
# Key of the fingerprint of an archived person's codice fiscale (DEC-217), used only for
# that: set once and never changed, or who comes back is no longer recognised. Empty:
# archiving is not available.
QDC_IMPRONTA_CHIAVE = env("QDC_IMPRONTA_CHIAVE", default="")
# Encrypts the secrets saved in the settings, such as the SMTP password (DEC-277).
QDC_CHIAVE_SEGRETI = env("QDC_CHIAVE_SEGRETI", default="")
# PayPal's sandbox, with invented money (DEC-533): only in development and on a test server.
# On the group's real server its payments would end in the receipts and the cash book.
QDC_PAYPAL_PROVA = env.bool("QDC_PAYPAL_PROVA", default=False)
# Where PayPal reaches the app, when it is not the app's own address: a test server closed to
# the internet but for this path. Empty: the app's address.
QDC_PAYPAL_AVVISI_URL = env("QDC_PAYPAL_AVVISI_URL", default="")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "senza_segreti": {"()": "apps.core.segreti_negli_indirizzi.SenzaSegreti"},
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "filters": ["senza_segreti"]}},
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", default="INFO")},
}
