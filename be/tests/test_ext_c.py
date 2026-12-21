import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from app.core.errors import AppError
from app.core.schema import DocType
from app.ext.c import LLMExtractor
from app.main import create_app
from fastapi.testclient import TestClient


def _ocr_sample() -> dict:
    return {
        "pages": [
            {
                "page": 1,
                "width": 900,
                "height": 1100,
                "words": [
                    {"text": "INV-2026-01", "bbox": [200, 90, 310, 110], "conf": 0.96, "page": 1},
                    {"text": "2026-03-05", "bbox": [200, 130, 300, 150], "conf": 0.94, "page": 1},
                ],
            }
        ],
        "text": "Invoice No: INV-2026-01 Date: 2026-03-05",
    }


def test_llm_extractor_retries_exact_n_times_on_bad_json(monkeypatch):
    calls = 0
    sleeps: list[float] = []
    monkeypatch.setattr("app.ext.c.time.sleep", lambda s: sleeps.append(s))

    def bad_caller(_p, _m, _t, _to):
        nonlocal calls
        calls += 1
        return "{not valid json"

    ext = LLMExtractor(caller=bad_caller, max_retries=2, retry_backoff_sec=0.5)
    with pytest.raises(AppError) as exc_info:
        ext.extract(DocType.INVOICE, _ocr_sample())
    assert exc_info.value.code == "LLM_EXTRACT_FAILED"
    assert calls == 3  # 1 initial + 2 retries
    assert sleeps == [0.5, 1.0]


def test_llm_extractor_null_missing_and_not_in_ocr_flag():
    def fake_caller(_p, _m, _t, _to):
        return json.dumps(
            {
                "fields": {
                    "invoice_no": "INV-2026-01",
                    "issue_date": "2026-03-05",
                    "seller": "HALLUCINATED CORP",
                    "buyer": None,
                },
                "items": [],
            }
        )

    ext = LLMExtractor(caller=fake_caller, max_retries=1)
    out = ext.extract(DocType.INVOICE, _ocr_sample())
    fmap = {f.key: f for f in out.fields}

    assert fmap["invoice_no"].val_norm == "INV-2026-01"
    assert fmap["invoice_no"].bbox == [200, 90, 310, 110]
    assert fmap["buyer"].val_norm is None
    assert fmap["seller"].val_norm == "HALLUCINATED CORP"
    assert fmap["seller"].bbox is None
    assert "seller" in ext.not_in_ocr_fields


def test_gemini_sdk_generate_content_uses_defaults_and_extracts(monkeypatch):
    monkeypatch.setenv("CK_LLM_PROVIDER", "gemini")
    monkeypatch.setenv("CK_LLM_MODEL", "gemini-3.5-flash")
    monkeypatch.setenv("CK_LLM_KEY", "dummy-test-key")

    fake_resp = SimpleNamespace(
        text='```json\n'
        + json.dumps(
            {
                "fields": {
                    "invoice_no": "INV-2026-01",
                    "issue_date": "2026-03-05",
                },
                "items": [],
            }
        )
        + "\n```"
    )
    fake_client = MagicMock()
    fake_client.models.generate_content.return_value = fake_resp
    mock_client_cls = MagicMock(return_value=fake_client)
    monkeypatch.setattr("google.genai.Client", mock_client_cls)

    ext = LLMExtractor(max_retries=1, retry_backoff_sec=0.0)
    out = ext.extract(DocType.INVOICE, _ocr_sample())
    fmap = {f.key: f for f in out.fields}

    assert fmap["invoice_no"].val_norm == "INV-2026-01"
    assert fmap["issue_date"].val_norm == "2026-03-05"
    mock_client_cls.assert_called_once_with(api_key="dummy-test-key")
    kwargs = fake_client.models.generate_content.call_args.kwargs
    assert kwargs["model"] == "gemini-3.5-flash"
    cfg = kwargs["config"]
    assert cfg.response_mime_type == "application/json"
    assert str(cfg.thinking_config.thinking_level).lower().endswith("low")
    assert cfg.temperature is None
    assert cfg.top_p is None
    assert cfg.top_k is None
    assert cfg.thinking_config.thinking_budget is None
    assert "temperature" not in kwargs
    assert "top_p" not in kwargs
    assert "top_k" not in kwargs
    assert "thinking_budget" not in kwargs


def test_gemini_quota_and_billing_errors_map_to_vietnamese_app_error(monkeypatch):
    monkeypatch.setenv("CK_LLM_PROVIDER", "gemini")
    monkeypatch.setenv("CK_LLM_MODEL", "gemini-3.5-flash")
    monkeypatch.setenv("CK_LLM_KEY", "dummy-test-key")
    monkeypatch.setattr("app.ext.c.time.sleep", lambda _s: None)

    class _QuotaErr(Exception):
        status_code = 429

    fake_client = MagicMock()
    fake_client.models.generate_content.side_effect = _QuotaErr(
        "429 RESOURCE_EXHAUSTED quota exceeded"
    )
    monkeypatch.setattr("google.genai.Client", MagicMock(return_value=fake_client))

    ext = LLMExtractor(max_retries=1, retry_backoff_sec=0.01)
    with pytest.raises(AppError) as exc_q:
        ext.extract(DocType.INVOICE, _ocr_sample())
    assert exc_q.value.code == "LLM_QUOTA_EXCEEDED"
    assert exc_q.value.status_code == 429
    assert exc_q.value.fix

    fake_client.models.generate_content.side_effect = RuntimeError("Billing account not enabled")
    with pytest.raises(AppError) as exc_b:
        ext.extract(DocType.INVOICE, _ocr_sample())
    assert exc_b.value.code == "LLM_BILLING_ERROR"
    assert exc_b.value.status_code == 402
    assert exc_b.value.fix


def test_capabilities_requires_both_provider_and_key(monkeypatch, tmp_path):
    monkeypatch.setenv("CK_DB_URL", f"sqlite:///{tmp_path / 'cap.db'}")
    monkeypatch.setenv("CK_LLM_KEY", "dummy-key")
    monkeypatch.setenv("CK_LLM_PROVIDER", "")
    app = create_app()
    with TestClient(app) as client:
        caps = client.get("/api/capabilities").json()
        assert caps["methods"]["C"]["available"] is False
        assert caps["methods"]["C"]["code"] == "LLM_PROVIDER_MISSING"

    monkeypatch.setenv("CK_LLM_PROVIDER", "gemini")
    app2 = create_app()
    with TestClient(app2) as client2:
        caps2 = client2.get("/api/capabilities").json()
        assert caps2["methods"]["C"]["available"] is True
