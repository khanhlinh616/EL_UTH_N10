"""Application configuration loaded from environment variables (CK_*)."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    db_url: str = os.getenv("CK_DB_URL", "sqlite:///./data/ck15.db")
    data_dir: Path = Path(os.getenv("CK_DATA_DIR", "./data"))
    max_file_mb: int = int(os.getenv("CK_MAX_FILE_MB", "20"))
    max_pages: int = int(os.getenv("CK_MAX_PAGES", "20"))
    ocr_dpi: int = int(os.getenv("CK_OCR_DPI", "200"))


def get_settings() -> Settings:
    return Settings(
        db_url=os.getenv("CK_DB_URL", "sqlite:///./data/ck15.db"),
        data_dir=Path(os.getenv("CK_DATA_DIR", "./data")),
        max_file_mb=int(os.getenv("CK_MAX_FILE_MB", "20")),
        max_pages=int(os.getenv("CK_MAX_PAGES", "20")),
        ocr_dpi=int(os.getenv("CK_OCR_DPI", "200")),
    )
