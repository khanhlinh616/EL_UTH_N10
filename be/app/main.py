"""FastAPI application entrypoint."""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.evals import router as evals_router
from app.api.sets import router as sets_router
from app.core.config import Settings, get_settings
from app.core.db import make_engine, make_session_factory
from app.core.errors import AppError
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
            content={"code": exc.code, "message": exc.message},
        )

    @app.get("/api/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(sets_router)
    app.include_router(evals_router)

    register_ocr_runner("tesseract", run_tesseract)
    register_ocr_runner("paddle", run_paddle)
    register_extractor("A", RuleExtractor())
    register_extractor("B", LayoutLMv3Extractor())
    register_extractor("C", LLMExtractor())
    return app


app = create_app()
