"""FR-08: Method C (LLM JSON extraction with schema validation, retry, and NOT_IN_OCR)."""

import json
import logging
import os
from collections.abc import Callable
from typing import Any

import httpx

from app.core.errors import AppError
from app.core.norm import norm_cmp_str
from app.core.schema import DOC_SCHEMAS, DocType, ExtractedDoc
from app.ext.base import BaseExtractor, normalize_extracted_doc

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v1"

LLMCaller = Callable[[str, str, float, int], str]


def _default_llm_caller(prompt: str, model: str, temperature: float, timeout_sec: int) -> str:
    api_key = os.getenv("CK_LLM_KEY", "").strip()
    provider = os.getenv("CK_LLM_PROVIDER", "openai").strip().lower()
    if not api_key:
        raise AppError("LLM_KEY_MISSING", detail="CK_LLM_KEY env var is empty")

    if provider in ("openai", "openai_compat"):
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

    if provider == "gemini":
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent"
        )
        resp = httpx.post(
            url,
            headers={"x-goog-api-key": api_key},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": temperature,
                    "responseMimeType": "application/json",
                },
            },
            timeout=timeout_sec,
        )
        resp.raise_for_status()
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"]

    raise AppError(
        "LLM_EXTRACT_FAILED",
        detail=f"Unsupported CK_LLM_PROVIDER: {provider}",
        name="LLM",
    )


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
        self.model = model or os.getenv("CK_LLM_MODEL", "gpt-4o-mini")
        self.timeout_sec = (
            timeout_sec if timeout_sec is not None else int(os.getenv("CK_LLM_TIMEOUT_SEC", "30"))
        )
        self.not_in_ocr_fields: list[str] = []

    def extract(
        self, doc_type: DocType, ocr_data: dict[str, Any], image_paths: list[str] | None = None
    ) -> ExtractedDoc:
        self.not_in_ocr_fields = []
        prompt = _build_prompt(doc_type, ocr_data.get("text", ""))
        raw_resp = ""
        parsed: dict[str, Any] | None = None

        for attempt in range(self.max_retries + 1):
            try:
                raw_resp = self.caller(prompt, self.model, self.temperature, self.timeout_sec)
                data = json.loads(raw_resp)
                if not isinstance(data, dict) or not isinstance(data.get("fields"), dict):
                    raise ValueError("JSON must contain 'fields' object")
                parsed = data
                break
            except AppError:
                raise
            except Exception as exc:
                logger.warning(
                    "LLM attempt %d failed: %s; raw=%s", attempt + 1, exc, raw_resp[:200]
                )
                if attempt == self.max_retries:
                    raise AppError(
                        "LLM_EXTRACT_FAILED",
                        detail=f"LLM failed after {self.max_retries + 1} attempts: {exc}",
                        name=doc_type.value,
                    ) from exc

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
