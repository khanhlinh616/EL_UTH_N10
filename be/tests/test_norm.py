from app.core.norm import (
    norm_cmp_str,
    norm_currency,
    norm_date,
    norm_number,
    norm_qty,
    norm_text,
    norm_weight,
)


def test_norm_date_with_hint_and_invalid():
    val, ok = norm_date("05/03/2025", fmt_hint="dd/mm/yyyy")
    assert ok is True
    assert val == "2025-03-05"

    val_iso, ok_iso = norm_date("2025-03-05")
    assert ok_iso is True
    assert val_iso == "2025-03-05"

    val_bad, ok_bad = norm_date("31/02/2025", fmt_hint="dd/mm/yyyy")
    assert ok_bad is False
    assert val_bad == "31/02/2025"


def test_norm_number_separators_and_invalid():
    assert norm_number("1,250.50") == (1250.5, True)
    assert norm_number("1.250,50") == (1250.5, True)
    assert norm_number("0") == (0.0, True)
    assert norm_number("") == (None, True)
    val_bad, ok_bad = norm_number("abc")
    assert ok_bad is False
    assert val_bad == "abc"


def test_norm_weight_units_to_kg():
    val1, unit1, ok1 = norm_weight("1,250.50 kg")
    assert ok1 is True
    assert unit1 == "kg"
    assert val1 == 1250.5

    val2, unit2, ok2 = norm_weight("500 g")
    assert ok2 is True
    assert unit2 == "kg"
    assert val2 == 0.5

    val3, unit3, ok3 = norm_weight("100 lb")
    assert ok3 is True
    assert unit3 == "kg"
    assert abs(val3 - 45.359237) < 1e-4

    val4, unit4, ok4 = norm_weight("2 tấn")
    assert ok4 is True
    assert unit4 == "kg"
    assert val4 == 2000.0


def test_norm_qty_and_currency_and_text():
    qty, unit, ok = norm_qty("120 pcs")
    assert ok is True
    assert qty == 120.0
    assert unit == "pcs"

    assert norm_currency("usd") == "USD"
    assert norm_currency("$") == "USD"
    assert norm_text("   ") is None
    assert norm_cmp_str("  ABC  Co., Ltd.! ") == "abc co ltd"
