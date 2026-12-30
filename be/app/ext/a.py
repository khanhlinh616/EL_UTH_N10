"""FR-06: Method A (synonym + spatial + column-header rule extractor)."""

import json
import re
from pathlib import Path
from typing import Any

from app.core.schema import DocType, ExtractedDoc
from app.ext.base import BaseExtractor, normalize_extracted_doc

_DEFAULT_RULES_PATH = Path(__file__).with_name("rules_a.json")


def _norm_lbl(text: str) -> str:
    return " ".join(re.sub(r"[.:#]", " ", text.lower()).split())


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


def _extract_table_items(
    lines: list[list[dict[str, Any]]],
    col_rules: dict[str, list[str]],
) -> list[dict[str, Any]]:
    if not col_rules:
        return []

    header_idx: int | None = None
    col_positions: list[tuple[str, float]] = []

    for l_idx, line in enumerate(lines):
        norm_w = [_norm_lbl(w["text"]) for w in line]
        # Match multi-word column headers (e.g. "unit price") before shorter ones (e.g. "unit")
        candidates: list[tuple[int, str, list[str]]] = []
        for col_key, synonyms in col_rules.items():
            for syn in synonyms:
                toks = _norm_lbl(syn).split()
                if toks:
                    candidates.append((len(toks), col_key, toks))
        candidates.sort(key=lambda c: c[0], reverse=True)

        used_wi: set[int] = set()
        matched_keys: set[str] = set()
        matched_cols: list[tuple[str, float]] = []
        for _, col_key, syn_toks in candidates:
            if col_key in matched_keys:
                continue
            span_len = len(syn_toks)
            for wi in range(len(line) - span_len + 1):
                if any(j in used_wi for j in range(wi, wi + span_len)):
                    continue
                if norm_w[wi : wi + span_len] == syn_toks:
                    cx = (line[wi]["bbox"][0] + line[wi + span_len - 1]["bbox"][2]) / 2.0
                    matched_cols.append((col_key, cx))
                    matched_keys.add(col_key)
                    used_wi.update(range(wi, wi + span_len))
                    break
        if len(matched_cols) >= 2:
            header_idx = l_idx
            col_positions = sorted(matched_cols, key=lambda c: c[1])
            break

    if header_idx is None or not col_positions:
        return []

    items: list[dict[str, Any]] = []
    for line in lines[header_idx + 1 :]:
        line_txt = " ".join(w["text"] for w in line).strip()
        if not line_txt or set(line_txt) <= {"-", "_", "="}:
            continue
        low = _norm_lbl(line_txt)
        if any(
            stop in low
            for stop in (
                "total amount",
                "grand total",
                "invoice total",
                "tổng cộng",
                "total packages",
                "total net",
                "total gross",
            )
        ) or re.match(r"^(total|tổng|terms|payment|note)(\s|$)", low):
            break

        row_words: dict[str, list[str]] = {c[0]: [] for c in col_positions}
        for w in line:
            wx = (w["bbox"][0] + w["bbox"][2]) / 2.0
            best_col = min(col_positions, key=lambda c: abs(c[1] - wx))[0]
            row_words[best_col].append(w["text"])

        row = {k: " ".join(v).strip() for k, v in row_words.items() if v}
        if row and any(k in row for k in ("qty", "amount", "net_wt", "gross_wt")):
            items.append(row)
    return items


def extract_items_for_doc(
    doc_type: DocType,
    ocr_data: dict[str, Any],
    rules_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Extract table line items from OCR pages using column-header spatial alignment."""
    rules = json.loads((rules_path or _DEFAULT_RULES_PATH).read_text(encoding="utf-8"))
    col_rules: dict[str, list[str]] = rules.get(doc_type.value, {}).get("columns", {})
    if not col_rules:
        return []
    raw_items: list[dict[str, Any]] = []
    for page in ocr_data.get("pages", []):
        lines = _group_words_into_lines(page.get("words", []))
        raw_items.extend(_extract_table_items(lines, col_rules))
    return raw_items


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
        col_rules: dict[str, list[str]] = doc_rules.get("columns", {})
        date_fmt = doc_rules.get("date_format")

        raw_fields: dict[str, dict[str, Any]] = {}
        raw_items: list[dict[str, Any]] = []
        pages = ocr_data.get("pages", [])

        all_known_labels = sorted(
            {_norm_lbl(lbl) for lbls in field_rules.values() for lbl in lbls},
            key=len,
            reverse=True,
        )

        for page in pages:
            page_num = page.get("page", 1)
            lines = _group_words_into_lines(page.get("words", []))

            if col_rules:
                raw_items.extend(_extract_table_items(lines, col_rules))

            for field_key, labels in field_rules.items():
                if field_key in raw_fields:
                    continue
                candidates: list[dict[str, Any]] = []
                for lbl in labels:
                    lbl_n = _norm_lbl(lbl)
                    lbl_toks = lbl_n.split()
                    if not lbl_toks:
                        continue
                    for l_idx, line in enumerate(lines):
                        norm_w = [_norm_lbl(w["text"]) for w in line]
                        for wi in range(len(line) - len(lbl_toks) + 1):
                            if norm_w[wi : wi + len(lbl_toks)] != lbl_toks:
                                continue
                            lbl_end_x = line[wi + len(lbl_toks) - 1]["bbox"][2]
                            lbl_start_x = line[wi]["bbox"][0]

                            # 1. Same-line right, stopping before any next known label
                            right_words = line[wi + len(lbl_toks) :]
                            val_words: list[dict[str, Any]] = []
                            for rwi, rw in enumerate(right_words):
                                rem_norm = " ".join(_norm_lbl(x["text"]) for x in right_words[rwi:])
                                if any(
                                    rem_norm == kl or rem_norm.startswith(kl + " ")
                                    for kl in all_known_labels
                                ) and (rw["bbox"][0] - lbl_end_x > 20 or val_words):
                                    break
                                if rw["text"] in (":", "-", "|"):
                                    continue
                                val_words.append(rw)

                            # 2. Next-line below if same-line right is empty
                            if not val_words and l_idx + 1 < len(lines):
                                next_line = lines[l_idx + 1]
                                below_words = [
                                    nw
                                    for nw in next_line
                                    if nw["bbox"][2] >= lbl_start_x - 20
                                    and nw["bbox"][0] <= lbl_end_x + 180
                                ]
                                if below_words:
                                    val_words = below_words

                            val_txt = " ".join(w["text"] for w in val_words).strip(" :|-")
                            if not val_txt:
                                continue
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
                            break
                if candidates:
                    best = candidates[0]
                    best["candidates_count"] = len(candidates)
                    raw_fields[field_key] = best

        return normalize_extracted_doc(
            doc_type=doc_type,
            raw_fields=raw_fields,
            raw_items=raw_items,
            method="A",
            date_fmt_hint=date_fmt,
        )
