"""FastAPI application entrypoint."""

import os
import shutil
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.info import router as info_router
from app.api.sets import router as sets_router
from app.core.config import Settings, get_settings
from app.core.db import make_engine, make_session_factory
from app.core.errors import ERROR_CATALOG, AppError
from app.ext.a import RuleExtractor
from app.ext.b import LayoutLMv3Extractor
from app.ext.c import LLMExtractor
from app.models.db import Base
from app.ocr.paddle import run_paddle
from app.ocr.tess import run_tesseract
from app.svc.pipeline import register_extractor, register_ocr_runner


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    app = FastAPI(title="CargoLens Logistics Document Extraction & Validation API", version="0.1.0")

    engine = make_engine(cfg.db_url)
    Base.metadata.create_all(engine)
    app.state.settings = cfg
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def _app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message, "fix": exc.fix},
        )

    @app.get("/api/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/capabilities", tags=["health"])
    def capabilities() -> dict:
        tess_cmd = os.getenv("CK_TESSERACT_CMD", "tesseract")
        has_tess = bool(shutil.which(tess_cmd) or Path(tess_cmd).is_file())
        try:
            import paddleocr  # noqa: F401

            has_paddle = True
        except ImportError:
            has_paddle = False

        ckpt_dir = Path(os.getenv("CK_MODEL_B_DIR", "./data/ckpt/layoutlmv3"))
        has_ckpt = ckpt_dir.exists() and any(ckpt_dir.iterdir())
        has_llm_key = bool(os.getenv("CK_LLM_KEY", "").strip())

        def _cap(ok: bool, code: str | None = None, **fmt: object) -> dict:
            if ok:
                return {"available": True, "code": None, "message": None, "fix": None}
            _, msg_tpl, fix_tpl = ERROR_CATALOG[code or ""]
            return {
                "available": False,
                "code": code,
                "message": msg_tpl.format(**fmt) if fmt else msg_tpl,
                "fix": fix_tpl.format(**fmt) if fmt else fix_tpl,
            }

        return {
            "ocr": {
                "tesseract": _cap(
                    has_tess,
                    "OCR_ENGINE_MISSING",
                    engine="Tesseract",
                    method="A",
                    alt="PaddleOCR",
                ),
                "paddle": _cap(
                    has_paddle,
                    "OCR_ENGINE_MISSING",
                    engine="PaddleOCR",
                    method="B/C",
                    alt="Tesseract",
                ),
            },
            "methods": {
                "A": _cap(
                    has_tess,
                    "OCR_ENGINE_MISSING",
                    engine="Tesseract",
                    method="A",
                    alt="PaddleOCR",
                ),
                "B": _cap(has_ckpt, "NO_CKPT"),
                "C": _cap(has_llm_key, "LLM_KEY_MISSING"),
            },
        }

    app.include_router(sets_router)
    app.include_router(info_router)

    register_ocr_runner("tesseract", run_tesseract)
    register_ocr_runner("paddle", run_paddle)
    register_extractor("A", RuleExtractor())
    register_extractor("B", LayoutLMv3Extractor())
    register_extractor("C", LLMExtractor())
    return app


app = create_app()
