"""Value normalization utilities for FR-05."""

import re
from datetime import datetime

_WEIGHT_FACTORS_TO_KG: dict[str, float] = {
    "kg": 1.0,
    "kgs": 1.0,
    "kilogram": 1.0,
    "kilograms": 1.0,
    "g": 0.001,
    "gram": 0.001,
    "grams": 0.001,
    "lb": 0.45359237,
    "lbs": 0.45359237,
    "t": 1000.0,
    "ton": 1000.0,
    "tons": 1000.0,
    "mt": 1000.0,
    "tấn": 1000.0,
    "tan": 1000.0,
}

_CURRENCY_MAP: dict[str, str] = {
    "$": "USD",
    "us$": "USD",
    "usd": "USD",
    "€": "EUR",
    "eur": "EUR",
    "£": "GBP",
    "gbp": "GBP",
    "¥": "JPY",
    "jpy": "JPY",
    "đ": "VND",
    "vnd": "VND",
}

_DATE_FORMATS: dict[str, str] = {
    "yyyy-mm-dd": "%Y-%m-%d",
    "dd/mm/yyyy": "%d/%m/%Y",
    "dd-mm-yyyy": "%d-%m-%Y",
    "mm/dd/yyyy": "%m/%d/%Y",
    "yyyy/mm/dd": "%Y/%m/%d",
}


def norm_text(raw: str | int | float | None) -> str | None:
    if raw is None:
        return None
    s = " ".join(str(raw).strip().split())
    return s if s else None


def norm_cmp_str(raw: str | None) -> str:
    """Normalize string for comparison: lowercase, strip punctuation, collapse spaces."""
    if raw is None:
        return ""
    cleaned = re.sub(r"[^\w\s]", " ", str(raw).lower())
    return " ".join(cleaned.split())


def norm_date(raw: str | None, fmt_hint: str | None = None) -> tuple[str | None, bool]:
    s = norm_text(raw)
    if s is None:
        return None, True

    candidates: list[str] = []
    if fmt_hint and fmt_hint.lower() in _DATE_FORMATS:
        candidates.append(_DATE_FORMATS[fmt_hint.lower()])
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%m/%d/%Y"):
        if fmt not in candidates:
            candidates.append(fmt)

    for fmt in candidates:
        try:
            dt = datetime.strptime(s, fmt)
            return dt.strftime("%Y-%m-%d"), True
        except ValueError:
            continue
    return s, False


def norm_number(raw: str | int | float | None) -> tuple[float | str | None, bool]:
    if raw is None:
        return None, True
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw), True

    s = norm_text(raw)
    if s is None:
        return None, True

    cleaned = re.sub(r"[$€£¥₫\s]", "", s)
    if not re.fullmatch(r"[+-]?[\d.,]+", cleaned):
        return s, False

    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            # 1.250,50 -> 1250.50
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            # 1,250.50 -> 1250.50
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        parts = cleaned.split(",")
        if len(parts[-1]) == 3 and len(parts[0].lstrip("+-")) <= 3:
            cleaned = cleaned.replace(",", "")
        else:
            cleaned = cleaned.replace(",", ".")

    try:
        return float(cleaned), True
    except ValueError:
        return s, False


def norm_weight(
    raw: str | int | float | None, default_unit: str = "kg"
) -> tuple[float | str | None, str | None, bool]:
    if raw is None:
        return None, None, True
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        factor = _WEIGHT_FACTORS_TO_KG.get(default_unit.lower(), 1.0)
        return float(raw) * factor, "kg", True

    s = norm_text(raw)
    if s is None:
        return None, None, True

    m = re.fullmatch(r"([+-]?[\d.,]+)\s*([a-zA-Z\u00C0-\u1EF9]+)?", s)
    if not m:
        return s, None, False

    num_part, unit_part = m.group(1), (m.group(2) or default_unit).lower()
    val, ok = norm_number(num_part)
    if not ok or not isinstance(val, float):
        return s, None, False

    factor = _WEIGHT_FACTORS_TO_KG.get(unit_part)
    if factor is None:
        return s, unit_part, False
    return val * factor, "kg", True


def norm_qty(raw: str | int | float | None) -> tuple[float | str | None, str | None, bool]:
    if raw is None:
        return None, None, True
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw), None, True

    s = norm_text(raw)
    if s is None:
        return None, None, True

    m = re.fullmatch(r"([+-]?[\d.,]+)\s*([a-zA-Z\u00C0-\u1EF9]+)?", s)
    if not m:
        return s, None, False
    val, ok = norm_number(m.group(1))
    unit = m.group(2).lower() if m.group(2) else None
    if not ok or not isinstance(val, float):
        return s, unit, False
    return val, unit, True


def norm_currency(raw: str | None) -> str | None:
    s = norm_text(raw)
    if s is None:
        return None
    low = s.lower()
    if low in _CURRENCY_MAP:
        return _CURRENCY_MAP[low]
    if re.fullmatch(r"[A-Za-z]{3}", s):
        return s.upper()
    return s.upper()
