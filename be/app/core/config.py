"""Application configuration loaded from environment variables (CK_*)."""

import os
from dataclasses import dataclass
from pathlib import Path


def load_dotenv(env_path: Path | None = None) -> None:
    """Load key=value pairs from .env into os.environ without overwriting existing vars."""
    path = env_path or Path(".env")
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k:
            os.environ.setdefault(k, v)


load_dotenv()


def _int_env(name: str, default: int) -> int:
    val = os.getenv(name, "").strip()
    return int(val) if val else default


@dataclass(frozen=True)
class Settings:
    db_url: str = os.getenv("CK_DB_URL", "sqlite:///./data/ck15.db")
    data_dir: Path = Path(os.getenv("CK_DATA_DIR", "./data"))
    max_file_mb: int = _int_env("CK_MAX_FILE_MB", 20)
    max_pages: int = _int_env("CK_MAX_PAGES", 20)
    ocr_dpi: int = _int_env("CK_OCR_DPI", 200)
    env: str = os.getenv("CK_ENV", "dev").strip().lower() or "dev"
    domain: str = os.getenv("CK_DOMAIN", "").strip()
    cors_origins: str = os.getenv("CK_CORS_ORIGINS", "").strip()
    rate_limit_per_min: int = _int_env("CK_RATE_LIMIT_PER_MIN", 60)
    login_rate_limit_per_min: int = _int_env("CK_LOGIN_RATE_LIMIT_PER_MIN", 10)
    max_jobs: int = _int_env("CK_MAX_JOBS", 1)
    llm_daily_max: int = _int_env("CK_LLM_DAILY_MAX", 0)
    fe_dist_dir: Path = Path(os.getenv("CK_FE_DIST_DIR", "./fe/dist"))
    jwt_secret: str = os.getenv("CK_JWT_SECRET", "").strip()
    jwt_expire_min: int = _int_env("CK_JWT_EXPIRE_MIN", 480)


def get_settings() -> Settings:
    load_dotenv()
    return Settings(
        db_url=os.getenv("CK_DB_URL", "sqlite:///./data/ck15.db"),
        data_dir=Path(os.getenv("CK_DATA_DIR", "./data")),
        max_file_mb=_int_env("CK_MAX_FILE_MB", 20),
        max_pages=_int_env("CK_MAX_PAGES", 20),
        ocr_dpi=_int_env("CK_OCR_DPI", 200),
        env=os.getenv("CK_ENV", "dev").strip().lower() or "dev",
        domain=os.getenv("CK_DOMAIN", "").strip(),
        cors_origins=os.getenv("CK_CORS_ORIGINS", "").strip(),
        rate_limit_per_min=_int_env("CK_RATE_LIMIT_PER_MIN", 60),
        login_rate_limit_per_min=_int_env("CK_LOGIN_RATE_LIMIT_PER_MIN", 10),
        max_jobs=_int_env("CK_MAX_JOBS", 1),
        llm_daily_max=_int_env("CK_LLM_DAILY_MAX", 0),
        fe_dist_dir=Path(os.getenv("CK_FE_DIST_DIR", "./fe/dist")),
        jwt_secret=os.getenv("CK_JWT_SECRET", "").strip(),
        jwt_expire_min=_int_env("CK_JWT_EXPIRE_MIN", 480),
    )
