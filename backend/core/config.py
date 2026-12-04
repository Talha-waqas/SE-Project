"""Fail-closed environment and runtime configuration for the Velocity Flask backend."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class ConfigurationError(RuntimeError):
    """Raised when required server configuration or secrets are missing or invalid."""


def _load_dotenv(dotenv_path: Path) -> None:
    if not dotenv_path.is_file():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(raw: str | None, default: int, name: str, minimum: int = 1) -> int:
    if raw is None or raw.strip() == "":
        return default
    try:
        parsed = int(raw.strip())
    except ValueError as exc:
        raise ConfigurationError(f"Invalid integer for {name}.") from exc
    if parsed < minimum:
        raise ConfigurationError(f"{name} must be >= {minimum}.")
    return parsed


@dataclass(frozen=True)
class Settings:
    project_root: Path
    app_env: str
    host: str
    port: int
    database_path: Path
    session_secret: str
    allowed_origins: tuple[str, ...]
    cookie_secure: bool
    admin_session_idle_ttl: int
    admin_session_absolute_ttl: int
    max_content_length: int
    testing: bool = False


def load_settings(
    project_root: Path | None = None,
    overrides: dict[str, Any] | None = None,
) -> Settings:
    root = (project_root or Path(__file__).resolve().parents[2]).resolve()
    overrides = overrides or {}

    if not overrides.get("TESTING"):
        _load_dotenv(root / ".env")

    def get_val(key: str, default: str | None = None) -> str | None:
        if key in overrides and overrides[key] is not None:
            return str(overrides[key])
        return os.environ.get(key, default)

    testing = bool(overrides.get("TESTING", False))
    is_vercel = not testing and (os.environ.get("VERCEL") == "1" or bool(os.environ.get("VERCEL_URL")))
    default_env = "test" if testing else ("production" if is_vercel else "development")
    app_env = (get_val("APP_ENV", default_env) or default_env).lower()
    if app_env not in {"development", "test", "production"}:
        raise ConfigurationError("APP_ENV must be one of: development, test, production.")

    session_secret = (get_val("SESSION_SECRET") or "").strip()
    if (
        len(session_secret) < 32
        or session_secret.startswith("replace-with")
        or session_secret.lower() in {"changeme", "secret", "dev-secret"}
    ):
        raise ConfigurationError(
            "SESSION_SECRET is missing, insecure, or shorter than 32 characters. "
            "Set a strong random SESSION_SECRET in .env (e.g. `python -c \"import secrets; print(secrets.token_hex(32))\"`)."
        )

    default_db_path = "/tmp/velocity.db" if is_vercel else "instance/velocity.db"
    raw_db_path = get_val("DATABASE_PATH", default_db_path) or default_db_path
    db_path = Path(raw_db_path)
    if not db_path.is_absolute():
        db_path = (root / db_path).resolve()

    raw_origins = get_val("APP_ORIGIN", "http://127.0.0.1:5000,http://localhost:5000") or ""
    origins_list = [o.strip().rstrip("/") for o in raw_origins.split(",") if o.strip()]
    if is_vercel:
        for env_host_key in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL"):
            host_val = (os.environ.get(env_host_key) or "").strip().rstrip("/")
            if host_val:
                origin_url = host_val if host_val.startswith("http") else f"https://{host_val}"
                if origin_url not in origins_list:
                    origins_list.append(origin_url)
    allowed_origins = tuple(origins_list)
    if not allowed_origins:
        raise ConfigurationError("APP_ORIGIN must specify at least one valid origin.")

    cookie_secure_default = app_env == "production"
    cookie_secure = _parse_bool(get_val("COOKIE_SECURE"), default=cookie_secure_default)
    if app_env == "production" and not cookie_secure:
        raise ConfigurationError("COOKIE_SECURE cannot be false when APP_ENV=production.")

    return Settings(
        project_root=root,
        app_env=app_env,
        host=get_val("HOST", "127.0.0.1") or "127.0.0.1",
        port=_parse_int(get_val("PORT"), 5000, "PORT", minimum=1),
        database_path=db_path,
        session_secret=session_secret,
        allowed_origins=allowed_origins,
        cookie_secure=cookie_secure,
        admin_session_idle_ttl=_parse_int(
            get_val("ADMIN_SESSION_IDLE_TTL"), 1800, "ADMIN_SESSION_IDLE_TTL", minimum=60
        ),
        admin_session_absolute_ttl=_parse_int(
            get_val("ADMIN_SESSION_ABSOLUTE_TTL"), 28800, "ADMIN_SESSION_ABSOLUTE_TTL", minimum=300
        ),
        max_content_length=1_048_576,  # 1 MiB strict request limit
        testing=testing,
    )
