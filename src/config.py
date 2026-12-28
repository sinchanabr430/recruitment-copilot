"""Central configuration (paths, limits and environment-driven settings).

Secrets (ATS credentials etc.) are NEVER stored in the database or the code. They are read from
environment variables, a local ``.env`` file (git-ignored) or Streamlit secrets - see ``.env.example``.
"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
PROFILES_DIR = DATA_DIR / "profiles"
SAMPLES_DIR = DATA_DIR / "sample_resumes"
SKILLS_TAXONOMY_PATH = DATA_DIR / "skills_taxonomy.json"
DB_PATH = DATA_DIR / "hiring.db"

SUPPORTED_EXTENSIONS = {".pdf", ".docx"}
MAX_FILE_MB = 10
MIN_TEXT_CHARS = 50          # below this we assume a scanned/empty document


def _load_dotenv(path: Path) -> None:
    """Tiny .env reader (KEY=VALUE per line). Real environment variables always win."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / ".env")


def env(name: str, default: str = "") -> str:
    """Read a setting from the environment, falling back to Streamlit secrets when running in the app."""
    value = os.environ.get(name)
    if value:
        return value
    try:                                   # optional: .streamlit/secrets.toml
        import streamlit as st
        return str(st.secrets.get(name, default))
    except Exception:
        return default


def env_bool(name: str, default: bool) -> bool:
    raw = env(name, "")
    return default if raw == "" else raw.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    try:
        return int(env(name, str(default)))
    except ValueError:
        return default


# ------------------------------------------------------------------ moderation
APP_ENV = env("APP_ENV", "development")                      # development | staging | production
# New candidate profiles (self sign-up, ATS import) stay hidden from recruiters until a moderator approves them.
MODERATION_ENFORCED = env_bool("MODERATION_ENFORCED", True)
# New recruiter-posted jobs stay hidden from candidates until a moderator approves them.
REQUIRE_JOB_APPROVAL = env_bool("REQUIRE_JOB_APPROVAL", True)

# ------------------------------------------------------------------ ATS integration
ATS_PROVIDER = env("ATS_PROVIDER", "")                       # "" (disabled) | greenhouse
ATS_HTTP_TIMEOUT = env_int("ATS_HTTP_TIMEOUT", 30)           # seconds per request
ATS_MAX_RETRIES = env_int("ATS_MAX_RETRIES", 4)
ATS_MAX_PAGES = env_int("ATS_MAX_PAGES", 200)                # hard stop against runaway pagination
ATS_AUTO_APPROVE_IMPORTS = env_bool("ATS_AUTO_APPROVE_IMPORTS", False)
GREENHOUSE_CLIENT_ID = env("GREENHOUSE_CLIENT_ID")
GREENHOUSE_CLIENT_SECRET = env("GREENHOUSE_CLIENT_SECRET")
GREENHOUSE_USER_ID = env("GREENHOUSE_USER_ID")               # optional "sub" (authorising Greenhouse user id)
GREENHOUSE_API_BASE = env("GREENHOUSE_API_BASE", "https://harvest.greenhouse.io")
GREENHOUSE_TOKEN_URL = env("GREENHOUSE_TOKEN_URL", "https://auth.greenhouse.io/token")
