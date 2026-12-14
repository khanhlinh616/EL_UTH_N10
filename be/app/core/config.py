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


@dataclass(frozen=True)
class Settings:
    db_url: str = os.getenv("CK_DB_URL", "sqlite:///./data/ck15.db")
    data_dir: Path = Path(os.getenv("CK_DATA_DIR", "./data"))
    max_file_mb: int = int(os.getenv("CK_MAX_FILE_MB", "20"))
    max_pages: int = int(os.getenv("CK_MAX_PAGES", "20"))
    ocr_dpi: int = int(os.getenv("CK_OCR_DPI", "200"))


def get_settings() -> Settings:
    load_dotenv()
    return Settings(
        db_url=os.getenv("CK_DB_URL", "sqlite:///./data/ck15.db"),
        data_dir=Path(os.getenv("CK_DATA_DIR", "./data")),
        max_file_mb=int(os.getenv("CK_MAX_FILE_MB", "20"))
        if os.getenv("CK_MAX_FILE_MB")
        else 20,
        max_pages=int(os.getenv("CK_MAX_PAGES", "20")),
        ocr_dpi=int(os.getenv("CK_OCR_DPI", "200")),
    )
