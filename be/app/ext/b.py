"""FR-07 & FR-20: Method B (LayoutLMv3 BIO token classification & sliding window)."""

import os
from pathlib import Path
from typing import Any

from app.core.errors import AppError
from app.core.schema import DOC_SCHEMAS, DocType, ExtractedDoc
from app.ext.base import BaseExtractor, normalize_extracted_doc


def build_bio_label_list() -> list[str]:
    """Generate deterministic BIO label list from DOC_SCHEMAS."""
    keys: set[str] = set()
    for schema in DOC_SCHEMAS.values():
        for f in schema.fields:
            keys.add(f.key)
    labels = ["O"]
    for k in sorted(keys):
        labels.append(f"B-{k}")
        labels.append(f"I-{k}")
    return labels


def scale_bbox_to_1000(bbox: list[float], width: int, height: int) -> list[int]:
    w = max(1.0, float(width))
    h = max(1.0, float(height))
    return [
        max(0, min(1000, int(round(bbox[0] * 1000.0 / w)))),
        max(0, min(1000, int(round(bbox[1] * 1000.0 / h)))),
        max(0, min(1000, int(round(bbox[2] * 1000.0 / w)))),
        max(0, min(1000, int(round(bbox[3] * 1000.0 / h)))),
    ]


def assign_bio_tags(
    words: list[dict[str, Any]], field_bboxes: dict[str, list[float]]
) -> list[str]:
    """Assign BIO tags to OCR words whose centers fall inside ground-truth field bboxes."""
    tags = ["O"] * len(words)
    for key, fbox in field_bboxes.items():
        first = True
        for idx, w in enumerate(words):
            wb = w["bbox"]
            cx = (wb[0] + wb[2]) / 2.0
            cy = (wb[1] + wb[3]) / 2.0
            if fbox[0] <= cx <= fbox[2] and fbox[1] <= cy <= fbox[3]:
                tags[idx] = f"B-{key}" if first else f"I-{key}"
                first = False
    return tags


def sliding_window_slices(
    total_len: int, max_len: int = 384, stride: int = 128
) -> list[tuple[int, int]]:
    """Split a long word sequence into overlapping windows covering every word."""
    if total_len <= 0:
        return []
    if total_len <= max_len:
        return [(0, total_len)]
    windows: list[tuple[int, int]] = []
    start = 0
    while start < total_len:
        end = min(total_len, start + max_len)
        windows.append((start, end))
        if end == total_len:
            break
        start += max(1, max_len - stride)
    return windows


def decode_bio_entities(
    words: list[dict[str, Any]],
    tags: list[str],
    probs: list[float],
    page_num: int,
) -> dict[str, dict[str, Any]]:
    """Group BIO-tagged words into field entities, keeping highest-confidence candidate."""
    entities: dict[str, dict[str, Any]] = {}
    cur_key: str | None = None
    cur_words: list[dict[str, Any]] = []
    cur_probs: list[float] = []

    def _flush() -> None:
        nonlocal cur_key, cur_words, cur_probs
        if cur_key and cur_words:
            conf = sum(cur_probs) / len(cur_probs) if cur_probs else 0.0
            prev = entities.get(cur_key)
            if prev is None or conf > (prev.get("conf") or 0.0):
                entities[cur_key] = {
                    "raw_text": " ".join(w["text"] for w in cur_words),
                    "conf": conf,
                    "bbox": [
                        min(w["bbox"][0] for w in cur_words),
                        min(w["bbox"][1] for w in cur_words),
                        max(w["bbox"][2] for w in cur_words),
                        max(w["bbox"][3] for w in cur_words),
                    ],
                    "page": page_num,
                }
        cur_key = None
        cur_words = []
        cur_probs = []

    for w, tag, prob in zip(words, tags, probs, strict=False):
        if tag.startswith("B-"):
            _flush()
            cur_key = tag[2:]
            cur_words = [w]
            cur_probs = [prob]
        elif tag.startswith("I-") and cur_key == tag[2:]:
            cur_words.append(w)
            cur_probs.append(prob)
        else:
            _flush()
    _flush()
    return entities


class LayoutLMv3Extractor(BaseExtractor):
    method = "B"

    def __init__(self, model_dir: Path | None = None) -> None:
        self.model_dir = model_dir or Path(
            os.getenv("CK_MODEL_B_DIR", "./data/ckpt/layoutlmv3")
        )
        self._model: Any = None
        self._processor: Any = None
        self.device: str = "cpu"

    def _resolve_ckpt_dir(self) -> Path:
        best_dir = self.model_dir / "best"
        if best_dir.is_dir() and not (self.model_dir / "config.json").exists():
            return best_dir
        return self.model_dir

    def _load_model(self) -> None:
        if self._model is not None:
            return
        ckpt_dir = self._resolve_ckpt_dir()
        if not ckpt_dir.exists() or not any(ckpt_dir.iterdir()):
            raise AppError(
                503,
                "MODEL_B_MISSING",
                "chưa có mô hình cho phương pháp B",
            )
        try:
            import torch
            from transformers import AutoModelForTokenClassification, AutoProcessor
        except ImportError as exc:
            raise AppError(
                503,
                "MODEL_B_UNAVAILABLE",
                f"transformers/torch not installed: {exc}",
            ) from exc

        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self._processor = AutoProcessor.from_pretrained(str(ckpt_dir), apply_ocr=False)
        self._model = AutoModelForTokenClassification.from_pretrained(str(ckpt_dir)).to(
            self.device
        )
        if hasattr(self._model, "use_kernels"):
            self._model.use_kernels = False
        self._model.eval()

    def extract(
        self, doc_type: DocType, ocr_data: dict[str, Any], image_paths: list[str] | None = None
    ) -> ExtractedDoc:
        self._load_model()
        import torch
        from PIL import Image

        id2label = self._model.config.id2label
        raw_fields: dict[str, dict[str, Any]] = {}

        for p_idx, page in enumerate(ocr_data.get("pages", [])):
            words = page.get("words", [])
            if not words:
                continue
            w_px = page.get("width", 900)
            h_px = page.get("height", 1100)
            img = (
                Image.open(image_paths[p_idx]).convert("RGB")
                if image_paths and p_idx < len(image_paths)
                else Image.new("RGB", (w_px, h_px), "white")
            )

            word_tags = ["O"] * len(words)
            word_probs = [0.0] * len(words)
            for s, e in sliding_window_slices(len(words), max_len=256, stride=64):
                chunk_words = [w["text"] for w in words[s:e]]
                chunk_boxes = [scale_bbox_to_1000(w["bbox"], w_px, h_px) for w in words[s:e]]
                enc = self._processor(
                    img,
                    chunk_words,
                    boxes=chunk_boxes,
                    return_tensors="pt",
                    truncation=True,
                    max_length=512,
                ).to(self.device)
                with torch.no_grad():
                    logits = self._model(**enc).logits[0]
                    probs = torch.softmax(logits, dim=-1)
                    pred_ids = probs.argmax(dim=-1).tolist()
                    pred_scores = probs.max(dim=-1).values.tolist()

                word_ids = enc.word_ids(batch_index=0)
                seen_w: set[int] = set()
                for tok_i, wid in enumerate(word_ids):
                    if wid is None or wid in seen_w:
                        continue
                    seen_w.add(wid)
                    global_i = s + wid
                    if global_i < len(words) and pred_scores[tok_i] >= word_probs[global_i]:
                        word_probs[global_i] = float(pred_scores[tok_i])
                        word_tags[global_i] = id2label[int(pred_ids[tok_i])]

            page_entities = decode_bio_entities(
                words, word_tags, word_probs, page.get("page", p_idx + 1)
            )
            for k, v in page_entities.items():
                if k not in raw_fields or (v.get("conf") or 0.0) > (
                    raw_fields[k].get("conf") or 0.0
                ):
                    raw_fields[k] = v

        return normalize_extracted_doc(
            doc_type=doc_type,
            raw_fields=raw_fields,
            raw_items=[],
            method="B",
        )
