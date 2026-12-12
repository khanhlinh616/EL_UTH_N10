"""FR-06: Method A (regex and coordinate-based rule extractor)."""

import json
import re
from pathlib import Path
from typing import Any

from app.core.schema import DocType, ExtractedDoc
from app.ext.base import BaseExtractor, normalize_extracted_doc

_DEFAULT_RULES_PATH = Path(__file__).with_name("rules_a.json")


def _group_words_into_lines(words: list[dict[str, Any]], y_tol: float = 12.0) -> list[list[dict]]:
    sorted_w = sorted(words, key=lambda w: (w["bbox"][1], w["bbox"][0]))
    lines: list[list[dict]] = []
    for w in sorted_w:
        if not lines:
            lines.append([w])
            continue
        last_y = lines[-1][0]["bbox"][1]
        if abs(w["bbox"][1] - last_y) <= y_tol:
            lines[-1].append(w)
            lines[-1].sort(key=lambda x: x["bbox"][0])
        else:
            lines.append([w])
    return lines


def _merge_bbox(words: list[dict[str, Any]]) -> list[float] | None:
    if not words:
        return None
    return [
        min(w["bbox"][0] for w in words),
        min(w["bbox"][1] for w in words),
        max(w["bbox"][2] for w in words),
        max(w["bbox"][3] for w in words),
    ]


class RuleExtractor(BaseExtractor):
    method = "A"

    def __init__(self, rules_path: Path | None = None) -> None:
        self.rules_path = rules_path or _DEFAULT_RULES_PATH
        self.rules = json.loads(self.rules_path.read_text(encoding="utf-8"))

    def extract(
        self, doc_type: DocType, ocr_data: dict[str, Any], image_paths: list[str] | None = None
    ) -> ExtractedDoc:
        doc_rules = self.rules.get(doc_type.value, {})
        field_rules: dict[str, list[str]] = doc_rules.get("fields", {})
        date_fmt = doc_rules.get("date_format")

        raw_fields: dict[str, dict[str, Any]] = {}
        pages = ocr_data.get("pages", [])

        for page in pages:
            page_num = page.get("page", 1)
            lines = _group_words_into_lines(page.get("words", []))
            for field_key, labels in field_rules.items():
                if field_key in raw_fields:
                    continue
                candidates: list[dict[str, Any]] = []
                for lbl in labels:
                    pat = re.compile(rf"^{re.escape(lbl)}\s*:?\s*(.*)$", re.IGNORECASE)
                    for line in lines:
                        line_txt = " ".join(w["text"] for w in line)
                        m = pat.match(line_txt)
                        if m:
                            val_txt = m.group(1).strip()
                            if not val_txt:
                                continue
                            lbl_word_count = len(lbl.split())
                            val_words = line[lbl_word_count:] or line
                            confs = [w["conf"] for w in val_words if "conf" in w]
                            candidates.append(
                                {
                                    "raw_text": val_txt,
                                    "conf": sum(confs) / len(confs) if confs else None,
                                    "bbox": _merge_bbox(val_words),
                                    "page": page_num,
                                }
                            )
                            break
                if candidates:
                    best = candidates[0]
                    best["candidates_count"] = len(candidates)
                    raw_fields[field_key] = best

        return normalize_extracted_doc(
            doc_type=doc_type,
            raw_fields=raw_fields,
            raw_items=[],
            method="A",
            date_fmt_hint=date_fmt,
        )
