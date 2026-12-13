"""FR-20: Fine-tune LayoutLMv3 on train/val splits (run on Colab GPU)."""

import argparse
import hashlib
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "be"))

from app.ext.b import assign_bio_tags, build_bio_label_list, scale_bbox_to_1000
from app.ocr.paddle import run_paddle


def _sha256_dir(ckpt_dir: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(ckpt_dir.rglob("*")):
        if p.is_file():
            h.update(p.name.encode("utf-8"))
            h.update(p.read_bytes())
    return h.hexdigest()


def train(
    data_dir: Path,
    out_dir: Path,
    log_path: Path,
    model_name: str = "microsoft/layoutlmv3-base",
    epochs: int = 5,
    batch_size: int = 2,
    lr: float = 5e-5,
    seed: int = 42,
) -> None:
    import numpy as np
    import torch
    from PIL import Image
    from torch.utils.data import Dataset
    from transformers import (
        AutoModelForTokenClassification,
        AutoProcessor,
        Trainer,
        TrainingArguments,
    )

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    splits = json.loads((data_dir / "splits.json").read_text(encoding="utf-8"))
    labels = build_bio_label_list()
    label2id = {lb: i for i, lb in enumerate(labels)}
    id2label = {i: lb for i, lb in enumerate(labels)}

    processor = AutoProcessor.from_pretrained(model_name, apply_ocr=False)

    def _build_examples(set_ids: list[str]) -> list[dict]:
        examples: list[dict] = []
        for sid in set_ids:
            gt = json.loads((data_dir / sid / "gt.json").read_text(encoding="utf-8"))
            for _dtype, doc in gt["docs"].items():
                img_path = doc["image_path"]
                ocr_res, _ = run_paddle(img_path, "image/png", dpi=200)
                page = ocr_res["pages"][0]
                words = page["words"]
                if not words:
                    continue
                tags = assign_bio_tags(words, doc["field_bboxes"])
                w_px, h_px = page["width"], page["height"]
                examples.append(
                    {
                        "image_path": img_path,
                        "words": [w["text"] for w in words],
                        "boxes": [scale_bbox_to_1000(w["bbox"], w_px, h_px) for w in words],
                        "word_labels": [label2id.get(t, 0) for t in tags],
                    }
                )
        return examples

    train_ex = _build_examples(splits["train"])
    val_ex = _build_examples(splits["val"])

    class _DocDataset(Dataset):
        def __init__(self, items: list[dict]) -> None:
            self.items = items

        def __len__(self) -> int:
            return len(self.items)

        def __getitem__(self, idx: int) -> dict:
            ex = self.items[idx]
            img = Image.open(ex["image_path"]).convert("RGB")
            enc = processor(
                img,
                ex["words"],
                boxes=ex["boxes"],
                word_labels=ex["word_labels"],
                truncation=True,
                padding="max_length",
                max_length=512,
                return_tensors="pt",
            )
            return {k: v.squeeze(0) for k, v in enc.items()}

    model = AutoModelForTokenClassification.from_pretrained(
        model_name, num_labels=len(labels), id2label=id2label, label2id=label2id
    )
    if hasattr(model, "use_kernels"):
        model.use_kernels = False

    device_info = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"
    t0 = time.perf_counter()

    def _compute_metrics(eval_pred: tuple) -> dict[str, float]:
        logits, gold = eval_pred
        preds = np.argmax(logits, axis=-1)
        tp = fp = fn = 0
        for p_seq, g_seq in zip(preds, gold, strict=False):
            for p_id, g_id in zip(p_seq, g_seq, strict=False):
                if int(g_id) < 0:
                    continue
                if int(p_id) == int(g_id) and int(g_id) != 0:
                    tp += 1
                else:
                    if int(p_id) != 0:
                        fp += 1
                    if int(g_id) != 0:
                        fn += 1
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        return {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)}

    args = TrainingArguments(
        output_dir=str(out_dir),
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        learning_rate=lr,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=1,
        load_best_model_at_end=True,
        metric_for_best_model="eval_f1",
        greater_is_better=True,
        fp16=torch.cuda.is_available(),
        seed=seed,
        logging_steps=10,
        report_to="none",
    )

    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=_DocDataset(train_ex),
        eval_dataset=_DocDataset(val_ex),
        compute_metrics=_compute_metrics,
    )
    trainer.train()
    best_dir = out_dir / "best"
    trainer.save_model(str(best_dir))
    processor.save_pretrained(str(best_dir))

    elapsed_s = time.perf_counter() - t0
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_payload = {
        "model_name": model_name,
        "seed": seed,
        "epochs": epochs,
        "batch_size": batch_size,
        "lr": lr,
        "hardware": device_info,
        "train_time_sec": round(elapsed_s, 2),
        "history": trainer.state.log_history,
        "best_ckpt_sha256": _sha256_dir(best_dir),
    }
    log_path.write_text(json.dumps(log_payload, indent=2), encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--data-dir", type=Path, default=Path("data/synth"))
    p.add_argument("--out-dir", type=Path, default=Path("data/ckpt/layoutlmv3"))
    p.add_argument("--log-path", type=Path, default=Path("logs/b_train.json"))
    p.add_argument("--epochs", type=int, default=5)
    p.add_argument("--batch-size", type=int, default=2)
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()
    train(
        data_dir=args.data_dir,
        out_dir=args.out_dir,
        log_path=args.log_path,
        epochs=args.epochs,
        batch_size=args.batch_size,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
