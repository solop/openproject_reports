# -*- coding: utf-8 -*-
"""Настройки подключения к PostgreSQL, OpenProject и HTTP-серверу отчёта."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import quote_plus

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent

DEFAULT_ZIP = PROJECT_DIR / "load_open_project_py.zip"

DEFAULT_POSTGRES_HOST = "127.0.0.1"
DEFAULT_POSTGRES_PORT = "5432"
DEFAULT_POSTGRES_DB = "gvc"
DEFAULT_POSTGRES_USER = "gvc"
DEFAULT_POSTGRES_PASSWORD = "gvc"

DEFAULT_OPENPROJECT_URL = ""
DEFAULT_OPENPROJECT_USERNAME = "apikey"


def _load_dotenv() -> None:
    """Подхватывает .env из корня проекта, если переменные ещё не заданы."""
    env_path = PROJECT_DIR / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv()


def postgres_host() -> str:
    return (os.environ.get("POSTGRES_HOST") or DEFAULT_POSTGRES_HOST).strip()


def postgres_port() -> str:
    return (os.environ.get("POSTGRES_PORT") or DEFAULT_POSTGRES_PORT).strip()


def postgres_db() -> str:
    return (os.environ.get("POSTGRES_DB") or DEFAULT_POSTGRES_DB).strip()


def postgres_user() -> str:
    return (os.environ.get("POSTGRES_USER") or DEFAULT_POSTGRES_USER).strip()


def postgres_password() -> str:
    return (os.environ.get("POSTGRES_PASSWORD") or DEFAULT_POSTGRES_PASSWORD).strip()


def build_database_url(
    *,
    host: str | None = None,
    port: str | None = None,
    db: str | None = None,
    user: str | None = None,
    password: str | None = None,
) -> str:
    host = host or postgres_host()
    port = port or postgres_port()
    db = db or postgres_db()
    user = user or postgres_user()
    password = password if password is not None else postgres_password()
    return (
        f"postgresql://{quote_plus(user)}:{quote_plus(password)}"
        f"@{host}:{port}/{db}"
    )


def database_url() -> str:
    """DSN PostgreSQL: DATABASE_URL или сборка из POSTGRES_*."""
    explicit = (os.environ.get("DATABASE_URL") or "").strip()
    if explicit:
        return explicit
    return build_database_url()


def flyway_jdbc_url() -> str:
    return (
        f"jdbc:postgresql://{postgres_host()}:{postgres_port()}/{postgres_db()}"
    )


def default_zip_path() -> Path:
    raw = (os.environ.get("OP_ZIP_PATH") or "").strip()
    return Path(raw) if raw else DEFAULT_ZIP


def default_project_root() -> Path:
    return PROJECT_DIR


def openproject_url() -> str:
    return (os.environ.get("OPENPROJECT_URL") or DEFAULT_OPENPROJECT_URL).strip()


def openproject_username() -> str:
    return (os.environ.get("OPENPROJECT_USERNAME") or DEFAULT_OPENPROJECT_USERNAME).strip()


def openproject_password() -> str:
    return (
        os.environ.get("OPENPROJECT_PASSWORD") or os.environ.get("OPENPROJECT_API_KEY") or ""
    ).strip()


def openproject_credentials() -> tuple[str, str, str]:
    """URL, логин и пароль/API-ключ OpenProject из окружения."""
    url = openproject_url()
    username = openproject_username()
    password = openproject_password()
    if not url:
        raise RuntimeError(
            "Задайте OPENPROJECT_URL в окружении или в файле .env "
            "(см. .env.example)."
        )
    if not password:
        raise RuntimeError(
            "Задайте OPENPROJECT_PASSWORD или OPENPROJECT_API_KEY в окружении "
            "или в файле .env (см. .env.example)."
        )
    return url, username, password


def report_host() -> str:
    return (os.environ.get("REPORT_HOST") or "127.0.0.1").strip()


def report_port() -> int:
    return int((os.environ.get("REPORT_PORT") or "8765").strip())
