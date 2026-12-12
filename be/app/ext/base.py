"""Base extractor interface and FR-05 common output normalization."""

import logging
from abc import ABC, abstractmethod
from typing import Any

from app.core.norm import norm_currency, norm_date, norm_number, norm_qty, norm_text, norm_weight
from app.core.schema import DOC_SCHEMAS, DocType, ExtractedDoc, ExtractedField, ExtractedItem

logger = logging.getLogger(__name__)


class BaseExtractor(ABC):
    method: str = "base"

    @abstractmethod
    def extract(
        self, doc_type: DocType, ocr_data: dict[str, Any], image_paths: list[str] | None = None
    ) -> ExtractedDoc:
        """Extract fields and items for a document according to FR-05 contract."""


def normalize_extracted_doc(
    doc_type: DocType,
    raw_fields: dict[str, dict[str, Any]],
    raw_items: list[dict[str, Any]],
    method: str,
    date_fmt_hint: str | None = None,
) -> ExtractedDoc:
    """Normalize raw extractor outputs into the FR-05 ExtractedDoc contract."""
    schema = DOC_SCHEMAS[doc_type]
    valid_field_keys = {f.key: f for f in schema.fields}
    valid_item_keys = {f.key: f for f in schema.item_fields}

    norm_fields: list[ExtractedField] = []
    for key, payload in raw_fields.items():
        if key not in valid_field_keys:
            logger.warning("Dropping unknown field '%s' for %s", key, doc_type.value)
            continue
        fspec = valid_field_keys[key]
        raw_val = payload.get("raw_text") if "raw_text" in payload else payload.get("val")
        unit: str | None = payload.get("unit")
        is_ok = True

        if raw_val is None or (isinstance(raw_val, str) and not raw_val.strip()):
            val_norm = None
            raw_text = None
        else:
            raw_text = str(raw_val)
            if fspec.dtype == "date":
                val_norm, is_ok = norm_date(raw_text, fmt_hint=date_fmt_hint)
            elif key in ("total_net_wt", "total_gross_wt", "net_wt", "gross_wt"):
                val_norm, unit, is_ok = norm_weight(raw_val)
            elif fspec.dtype == "number":
                val_norm, is_ok = norm_number(raw_val)
            elif key == "currency":
                val_norm = norm_currency(raw_text)
            else:
                val_norm = norm_text(raw_text)

        norm_fields.append(
            ExtractedField(
                key=key,
                val_norm=val_norm,
                raw_text=raw_text,
                unit=unit,
                conf=payload.get("conf"),
                bbox=payload.get("bbox"),
                page=payload.get("page"),
                method=method,  # type: ignore[arg-type]
                is_norm_ok=is_ok,
            )
        )

    # Ensure every schema field exists in output (null if missing)
    present_keys = {f.key for f in norm_fields}
    for fspec in schema.fields:
        if fspec.key not in present_keys:
            norm_fields.append(
                ExtractedField(key=fspec.key, val_norm=None, method=method)  # type: ignore[arg-type]
            )

    norm_items: list[ExtractedItem] = []
    if schema.item_fields:
        for idx, row in enumerate(raw_items):
            cleaned_row: dict[str, str | float | None] = {}
            for ikey, fspec in valid_item_keys.items():
                rval = row.get(ikey)
                if rval is None or (isinstance(rval, str) and not rval.strip()):
                    cleaned_row[ikey] = None
                elif ikey == "qty":
                    qval, qunit, qok = norm_qty(rval)
                    cleaned_row[ikey] = qval if qok else str(rval)
                    if qunit and not row.get("unit") and "unit" in valid_item_keys:
                        cleaned_row["unit"] = qunit
                elif ikey in ("net_wt", "gross_wt"):
                    wval, _wunit, wok = norm_weight(rval)
                    cleaned_row[ikey] = wval if wok else str(rval)
                elif fspec.dtype == "number":
                    nval, nok = norm_number(rval)
                    cleaned_row[ikey] = nval if nok else str(rval)
                else:
                    cleaned_row[ikey] = norm_text(rval)
            # Preserve explicit unit if already set
            if "unit" in valid_item_keys and row.get("unit") and not cleaned_row.get("unit"):
                cleaned_row["unit"] = norm_text(row.get("unit"))
            norm_items.append(ExtractedItem(row_idx=idx, values=cleaned_row))

    return ExtractedDoc(doc_type=doc_type, fields=norm_fields, items=norm_items)
