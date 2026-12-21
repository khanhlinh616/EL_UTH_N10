"""FastAPI application entrypoint."""

import importlib.util
import logging
import os
import shutil
import sys
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.auth import router as auth_router
from app.api.info import router as info_router
from app.api.sets import router as sets_router
from app.core.config import Settings, get_settings
from app.core.db import make_engine, make_session_factory
from app.core.errors import ERROR_CATALOG, AppError
from app.ext.a import RuleExtractor
from app.ext.b import LayoutLMv3Extractor
from app.ext.c import SUPPORTED_PROVIDERS, LLMExtractor, get_llm_daily_count
from app.models.db import Base
from app.ocr.paddle import run_paddle
from app.ocr.tess import run_tesseract
from app.svc.pipeline import register_extractor, register_ocr_runner


def _configure_logging() -> None:
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(
            level=logging.INFO,
            stream=sys.stdout,
            format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        )


def _cors_origins(cfg: Settings) -> list[str]:
    if cfg.cors_origins:
        return [o.strip() for o in cfg.cors_origins.split(",") if o.strip()]
    if cfg.env == "prod":
        if cfg.domain:
            return [f"https://{cfg.domain}"]
        return []
    return ["http://localhost:5173", "http://127.0.0.1:5173"]


def _client_ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for", "").strip()
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _rate_limited_response(limit: int) -> JSONResponse:
    _, msg_tpl, fix_tpl = ERROR_CATALOG["RATE_LIMITED"]
    return JSONResponse(
        status_code=429,
        content={
            "code": "RATE_LIMITED",
            "message": msg_tpl.format(limit=limit),
            "fix": fix_tpl,
        },
    )


def _allow_rate_limit(
    buckets: dict[str, deque[float]],
    lock: threading.Lock,
    key: str,
    limit: int,
) -> bool:
    if limit <= 0:
        return True
    now = time.monotonic()
    cutoff = now - 60.0
    with lock:
        q = buckets[key]
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
    return True


def create_app(settings: Settings | None = None) -> FastAPI:
    _configure_logging()
    cfg = settings or get_settings()
    is_prod = cfg.env == "prod"

    app = FastAPI(
        title="CargoLens Logistics Document Extraction & Validation API",
        version="0.1.0",
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
    )

    engine = make_engine(cfg.db_url)
    Base.metadata.create_all(engine)
    app.state.settings = cfg
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.job_semaphore = threading.BoundedSemaphore(max(1, cfg.max_jobs))
    rate_buckets: dict[str, deque[float]] = defaultdict(deque)
    rate_lock = threading.Lock()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins(cfg),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def _api_rate_limit(request: Request, call_next):
        path = request.url.path
        if path.startswith("/api/"):
            ip = _client_ip(request)
            if path == "/api/auth/login" and request.method == "POST":
                login_limit = cfg.login_rate_limit_per_min
                if not _allow_rate_limit(rate_buckets, rate_lock, f"login:{ip}", login_limit):
                    return _rate_limited_response(login_limit)
            api_limit = cfg.rate_limit_per_min
            if not _allow_rate_limit(rate_buckets, rate_lock, f"api:{ip}", api_limit):
                return _rate_limited_response(api_limit)
        return await call_next(request)

    @app.exception_handler(AppError)
    async def _app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message, "fix": exc.fix},
        )

    @app.get("/healthz", tags=["health"])
    def healthz():
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return {"status": "ok"}
        except Exception:
            return JSONResponse(status_code=503, content={"status": "error"})

    @app.get("/api/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/capabilities", tags=["health"])
    def capabilities() -> dict:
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

        tess_cmd = os.getenv("CK_TESSERACT_CMD", "tesseract")
        has_tess = bool(shutil.which(tess_cmd) or Path(tess_cmd).is_file())
        has_b_deps = (
            importlib.util.find_spec("torch") is not None
            and importlib.util.find_spec("transformers") is not None
        )
        if has_b_deps:
            try:
                import torch  # noqa: F401
            except ImportError:
                has_b_deps = False

        try:
            import paddleocr  # noqa: F401

            has_paddle = True
        except ImportError:
            has_paddle = False

        ckpt_dir = Path(os.getenv("CK_MODEL_B_DIR", "./data/ckpt/layoutlmv3"))
        has_ckpt = ckpt_dir.exists() and any(ckpt_dir.iterdir())
        if not has_ckpt:
            b_cap = _cap(False, "NO_CKPT")
        elif not has_b_deps:
            b_cap = _cap(False, "B_DEPS_MISSING")
        else:
            b_cap = _cap(True)
        llm_provider = os.getenv("CK_LLM_PROVIDER", "").strip().lower()
        has_llm_key = bool(os.getenv("CK_LLM_KEY", "").strip())
        has_valid_provider = llm_provider in SUPPORTED_PROVIDERS

        if not has_valid_provider:
            c_cap = _cap(False, "LLM_PROVIDER_MISSING", provider=llm_provider or "(trống)")
        elif not has_llm_key:
            c_cap = _cap(False, "LLM_KEY_MISSING")
        elif cfg.llm_daily_max > 0 and get_llm_daily_count(cfg.data_dir) >= cfg.llm_daily_max:
            c_cap = _cap(False, "LLM_DAILY_LIMIT", max_calls=cfg.llm_daily_max)
        else:
            c_cap = _cap(True)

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
                "B": b_cap,
                "C": c_cap,
            },
        }

    app.include_router(auth_router)
    app.include_router(sets_router)
    app.include_router(info_router)

    register_ocr_runner("tesseract", run_tesseract)
    register_ocr_runner("paddle", run_paddle)
    register_extractor("A", RuleExtractor())
    register_extractor("B", LayoutLMv3Extractor())
    register_extractor("C", LLMExtractor())

    fe_dist = cfg.fe_dist_dir
    index_file = fe_dist / "index.html"
    if index_file.is_file():
        assets_dir = fe_dist / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="fe-assets")

        @app.get("/", include_in_schema=False)
        def serve_spa_root():
            return FileResponse(index_file)

    return app


app = create_app()
