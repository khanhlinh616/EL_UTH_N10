import pytest
from app.core.errors import ERROR_CATALOG, AppError


@pytest.mark.parametrize(
    ("code", "kwargs", "expected_substr"),
    [
        (
            "OCR_ENGINE_MISSING",
            {"engine": "Tesseract", "method": "A", "alt": "PaddleOCR"},
            "Chưa cài Tesseract nên phương pháp A không đọc được chữ.",
        ),
        (
            "LLM_KEY_MISSING",
            {},
            "Chưa cấu hình khóa LLM nên phương pháp C chưa chạy được.",
        ),
        (
            "NO_CKPT",
            {},
            "Phương pháp B chưa có mô hình đã huấn luyện.",
        ),
        (
            "FILE_CORRUPT",
            {"name": "inv.pdf", "page": 1},
            "inv.pdf",
        ),
        (
            "FILE_TOO_BIG",
            {"name": "big.png", "max_mb": 20},
            "20 MB",
        ),
        (
            "FILE_TYPE",
            {"name": "bad.exe"},
            "bad.exe",
        ),
        (
            "NO_TEXT",
            {"name": "scan.pdf", "page": 2},
            "trang 2",
        ),
        (
            "NOT_DOC",
            {"name": "random.pdf", "doc_label": "hóa đơn"},
            "không giống hóa đơn",
        ),
    ],
)
def test_error_catalog_messages_and_fixes(code: str, kwargs: dict, expected_substr: str):
    assert code in ERROR_CATALOG
    err = AppError(code, detail="internal debug info", **kwargs)
    assert expected_substr in err.message
    assert err.fix
    assert "internal debug info" not in err.message
    assert "internal debug info" not in err.fix
