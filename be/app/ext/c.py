"""FR-08: Method C (LLM JSON extraction with schema validation, retry, and NOT_IN_OCR)."""

import json
import logging
import os
import re
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from app.core.errors import AppError
from app.core.norm import norm_cmp_str
from app.core.schema import DOC_SCHEMAS, DocType, ExtractedDoc
from app.ext.base import BaseExtractor, normalize_extracted_doc

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v1"
SUPPORTED_PROVIDERS = ("gemini", "openai", "openai_compat")
_LLM_QUOTA_LOCK = threading.Lock()

LLMCaller = Callable[[str, str, float, int], str]


def _usage_file(data_dir: Path | None = None) -> Path:
    base = data_dir or Path(os.getenv("CK_DATA_DIR", "./data"))
    return base / "llm_daily_usage.json"


def _today_str() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d")


def get_llm_daily_count(data_dir: Path | None = None) -> int:
    path = _usage_file(data_dir)
    with _LLM_QUOTA_LOCK:
        if not path.is_file():
            return 0
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return 0
        if data.get("date") != _today_str():
            return 0
        return int(data.get("count") or 0)


def check_llm_daily_quota(data_dir: Path | None = None, daily_max: int | None = None) -> None:
    cap = (
        daily_max
        if daily_max is not None
        else int(os.getenv("CK_LLM_DAILY_MAX", "0") or "0")
    )
    if cap <= 0:
        return
    used = get_llm_daily_count(data_dir)
    if used >= cap:
        raise AppError(
            "LLM_DAILY_LIMIT",
            detail=f"Daily LLM call cap reached: {used}/{cap}",
            max_calls=cap,
        )


def increment_llm_daily_count(data_dir: Path | None = None) -> int:
    path = _usage_file(data_dir)
    today = _today_str()
    with _LLM_QUOTA_LOCK:
        count = 0
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if data.get("date") == today:
                    count = int(data.get("count") or 0)
            except Exception:
                count = 0
        count += 1
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"date": today, "count": count}), encoding="utf-8")
        return count


def _extract_status_code(exc: Exception) -> int | None:
    resp = getattr(exc, "response", None)
    if resp is not None and getattr(resp, "status_code", None) is not None:
        return int(resp.status_code)
    code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    return int(code) if isinstance(code, int) else None


def _classify_api_error(exc: Exception, provider: str) -> AppError | None:
    status_code = _extract_status_code(exc)
    msg_low = str(exc).lower()

    if status_code == 402 or any(k in msg_low for k in ("billing", "payment required", "credit")):
        return AppError(
            "LLM_BILLING_ERROR",
            detail=f"{provider} billing error (status={status_code})",
        )
    if status_code in (401, 403) or any(
        k in msg_low for k in ("api key not valid", "invalid api key", "permission_denied")
    ):
        return AppError(
            "LLM_AUTH_FAILED",
            detail=f"{provider} auth error (status={status_code})",
        )
    if status_code == 429 or any(
        k in msg_low for k in ("quota", "resource_exhausted", "rate limit", "too many requests")
    ):
        return AppError(
            "LLM_QUOTA_EXCEEDED",
            detail=f"{provider} quota/rate-limit error (status={status_code})",
        )
    return None


def _call_openai(
    prompt: str, model: str, temperature: float, timeout_sec: int, api_key: str
) -> str:
    base_url = os.getenv("CK_LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    resp = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": model,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=timeout_sec,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _call_gemini(prompt: str, model: str, timeout_sec: int, api_key: str) -> str:
    from google import genai
    from google.genai import types

    _ = timeout_sec
    client = genai.Client(api_key=api_key)
    config = types.GenerateContentConfig(
        thinking_config=types.ThinkingConfig(thinking_level="low"),
        response_mime_type="application/json",
    )
    resp = client.models.generate_content(model=model, contents=prompt, config=config)
    return getattr(resp, "text", None) or ""


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL | re.IGNORECASE)
    return m.group(1).strip() if m else text


def _default_llm_caller(prompt: str, model: str, temperature: float, timeout_sec: int) -> str:
    api_key = os.getenv("CK_LLM_KEY", "").strip()
    provider = os.getenv("CK_LLM_PROVIDER", "").strip().lower()
    if not provider:
        raise AppError("LLM_PROVIDER_MISSING", provider="(trống)", detail="CK_LLM_PROVIDER empty")
    if provider not in SUPPORTED_PROVIDERS:
        raise AppError(
            "LLM_PROVIDER_MISSING",
            provider=provider,
            detail=f"Unsupported CK_LLM_PROVIDER: {provider}",
        )
    if not api_key:
        raise AppError("LLM_KEY_MISSING", detail="CK_LLM_KEY env var is empty")

    if provider in ("openai", "openai_compat"):
        check_llm_daily_quota()
        increment_llm_daily_count()
        return _call_openai(prompt, model, temperature, timeout_sec, api_key)
    check_llm_daily_quota()
    increment_llm_daily_count()
    return _call_gemini(prompt, model, timeout_sec, api_key)


def _build_prompt(doc_type: DocType, ocr_text: str) -> str:
    schema = DOC_SCHEMAS[doc_type]
    field_keys = [f.key for f in schema.fields]
    item_keys = [f.key for f in schema.item_fields]
    return (
        f"Extract fields from this {doc_type.value} OCR text. "
        f"Return ONLY valid JSON with keys 'fields' (object with keys {field_keys}) "
        f"and 'items' (array of objects with keys {item_keys}). "
        f"Use null for any missing field; do not invent values.\n\n"
        f"OCR TEXT:\n{ocr_text}"
    )


def _match_in_ocr(
    val: Any, ocr_data: dict[str, Any]
) -> tuple[list[float] | None, float | None, int | None, bool]:
    """Find value in OCR words to attach bbox/conf/page, or flag NOT_IN_OCR."""
    if val is None:
        return None, None, None, True
    target = norm_cmp_str(str(val))
    if not target:
        return None, None, None, True

    full_text_norm = norm_cmp_str(ocr_data.get("text", ""))
    if target not in full_text_norm:
        return None, None, None, False

    target_tokens = target.split()
    for page in ocr_data.get("pages", []):
        words = page.get("words", [])
        norm_words = [norm_cmp_str(w.get("text", "")) for w in words]
        for i in range(len(words)):
            if norm_words[i] == target:
                span = [words[i]]
            elif norm_words[i] == target_tokens[0]:
                end = min(len(words), i + len(target_tokens))
                if norm_words[i:end] != target_tokens:
                    continue
                span = words[i:end]
            else:
                continue
            bbox = [
                min(w["bbox"][0] for w in span),
                min(w["bbox"][1] for w in span),
                max(w["bbox"][2] for w in span),
                max(w["bbox"][3] for w in span),
            ]
            confs = [w["conf"] for w in span if "conf" in w]
            conf = sum(confs) / len(confs) if confs else None
            return bbox, conf, page.get("page", 1), True
    return None, None, None, True


class LLMExtractor(BaseExtractor):
    method = "C"

    def __init__(
        self,
        caller: LLMCaller | None = None,
        max_retries: int | None = None,
        temperature: float | None = None,
        model: str | None = None,
        timeout_sec: int | None = None,
        retry_backoff_sec: float = 0.5,
    ) -> None:
        self.caller = caller or _default_llm_caller
        self.max_retries = (
            max_retries if max_retries is not None else int(os.getenv("CK_LLM_MAX_RETRIES", "2"))
        )
        self.temperature = (
            temperature
            if temperature is not None
            else float(os.getenv("CK_LLM_TEMPERATURE", "0.0"))
        )
        env_model = os.getenv("CK_LLM_MODEL", "").strip()
        env_provider = os.getenv("CK_LLM_PROVIDER", "").strip().lower()
        default_model = "gemini-3.5-flash" if env_provider == "gemini" else "gpt-4o-mini"
        self.model = model or env_model or default_model
        self.timeout_sec = (
            timeout_sec if timeout_sec is not None else int(os.getenv("CK_LLM_TIMEOUT_SEC", "120"))
        )
        self.retry_backoff_sec = retry_backoff_sec
        self.not_in_ocr_fields: list[str] = []

    def extract(
        self, doc_type: DocType, ocr_data: dict[str, Any], image_paths: list[str] | None = None
    ) -> ExtractedDoc:
        self.not_in_ocr_fields = []
        prompt = _build_prompt(doc_type, ocr_data.get("text", ""))
        raw_resp = ""
        parsed: dict[str, Any] | None = None
        provider = os.getenv("CK_LLM_PROVIDER", "").strip().lower() or "llm"

        for attempt in range(self.max_retries + 1):
            try:
                raw_resp = self.caller(prompt, self.model, self.temperature, self.timeout_sec)
                data = json.loads(_strip_json_fences(raw_resp))
                if not isinstance(data, dict) or not isinstance(data.get("fields"), dict):
                    raise ValueError("JSON must contain 'fields' object")
                parsed = data
                break
            except AppError:
                raise
            except Exception as exc:
                classified = _classify_api_error(exc, provider)
                if classified is not None and classified.code in (
                    "LLM_AUTH_FAILED",
                    "LLM_BILLING_ERROR",
                ):
                    raise classified from exc
                logger.warning(
                    "LLM attempt %d failed (%s); raw=%s",
                    attempt + 1,
                    type(exc).__name__,
                    raw_resp[:200],
                )
                if attempt == self.max_retries:
                    if classified is not None:
                        raise classified from exc
                    raise AppError(
                        "LLM_EXTRACT_FAILED",
                        detail=f"LLM failed after {self.max_retries + 1} attempts: "
                        f"{type(exc).__name__}",
                        name=doc_type.value,
                    ) from exc
                if self.retry_backoff_sec > 0:
                    time.sleep(self.retry_backoff_sec * (2**attempt))

        assert parsed is not None
        raw_fields_in = parsed.get("fields", {})
        raw_items_in = parsed.get("items", []) or []

        enriched_fields: dict[str, dict[str, Any]] = {}
        for k, v in raw_fields_in.items():
            bbox, conf, page, in_ocr = _match_in_ocr(v, ocr_data)
            if not in_ocr:
                self.not_in_ocr_fields.append(k)
            enriched_fields[k] = {
                "raw_text": v,
                "bbox": bbox,
                "conf": conf,
                "page": page,
            }

        return normalize_extracted_doc(
            doc_type=doc_type,
            raw_fields=enriched_fields,
            raw_items=raw_items_in,
            method="C",
        )
