"""App settings, read from environment variables or a .env file."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent

# .env in the project root wins, then backend/.env
load_dotenv(ROOT_DIR / ".env")
load_dotenv(BACKEND_DIR / ".env")


def _bool(name: str, default: bool) -> bool:
    v = os.getenv(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


ON_VERCEL = bool(os.getenv("VERCEL"))
# Vercel only allows writing to /tmp (and wipes it), so use DATABASE_URL there.
DATA_DIR = Path(os.getenv("DATA_DIR", "/tmp/journal" if ON_VERCEL else str(ROOT_DIR / "data")))

# Local default is a SQLite file. For Vercel set DATABASE_URL to a Postgres URL, e.g.
# postgresql+psycopg://user:pass@host/db?sslmode=require
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if not DATABASE_URL:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DATABASE_URL = f"sqlite:///{(DATA_DIR / 'journal.db').as_posix()}"
elif DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len("postgres://"):]
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len("postgresql://"):]

ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
SECRET_KEY = os.getenv("SECRET_KEY") or ""
if not SECRET_KEY:
    if ON_VERCEL:
        raise RuntimeError("SECRET_KEY must be configured in Vercel environment variables.")
    # Stable per-install key for local use. On Vercel always set SECRET_KEY.
    key_file = DATA_DIR / ".secret_key"
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if key_file.exists():
            SECRET_KEY = key_file.read_text().strip()
        else:
            SECRET_KEY = secrets.token_hex(32)
            key_file.write_text(SECRET_KEY)
    except OSError:
        SECRET_KEY = secrets.token_hex(32)

TOKEN_TTL_HOURS = int(os.getenv("TOKEN_TTL_HOURS", "168"))
PUBLIC_READ = _bool("PUBLIC_READ", False)
LOAD_SAMPLE_IF_EMPTY = _bool("LOAD_SAMPLE_IF_EMPTY", False)
MAX_UPLOAD_MB = float(os.getenv("MAX_UPLOAD_MB", "4"))
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
INITIAL_OWNER_EMAIL = os.getenv("INITIAL_OWNER_EMAIL", "").strip().lower()
REGISTRATION_MODE = os.getenv("REGISTRATION_MODE", "admin_approval").strip().lower()
if REGISTRATION_MODE not in ("email", "admin_approval"):
    raise RuntimeError("REGISTRATION_MODE must be 'email' or 'admin_approval'.")
_default_app_url = (
    f"https://{os.getenv('VERCEL_URL')}" if os.getenv("VERCEL_URL") else ""
) if ON_VERCEL else "http://127.0.0.1:8000"
APP_BASE_URL = os.getenv("APP_BASE_URL", _default_app_url).rstrip("/")
if ON_VERCEL and not APP_BASE_URL:
    raise RuntimeError("APP_BASE_URL must be configured in Vercel environment variables.")
ACCOUNT_LIMIT = int(os.getenv("ACCOUNT_LIMIT", "3"))
METAAPI_TOKEN = os.getenv("METAAPI_TOKEN", "").strip()
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "").strip()
SMTP_USE_TLS = _bool("SMTP_USE_TLS", True)
SMTP_USE_SSL = _bool("SMTP_USE_SSL", False)
DEV_EMAIL_LINKS = _bool("DEV_EMAIL_LINKS", False)

# Built React app, served by FastAPI when present (one-click local mode).
FRONTEND_DIST = Path(os.getenv("FRONTEND_DIST", str(ROOT_DIR / "frontend" / "dist")))
