# Báo cáo thực nghiệm CargoLens: Trích xuất và kiểm tra bộ chứng từ logistics số

## 1. Thiết lập thực nghiệm

- **Dữ liệu giả lập**: Sinh bởi `scripts/gen.py` với `seed=42`, `num_sets=60` (mỗi bộ tối đa 3 chứng từ: `invoice`, `packing_list`, `bill_of_lading`), mức nhiễu `light`, tỷ lệ bộ lỗi `error_rate=0.3`, trên 4 template (`tpl_0`, `tpl_1`, `tpl_2`, `tpl_3`).
- **Chia tập theo bộ chứng từ** (`data/synth/splits.json`, không rò rỉ giữa các tập):
  - `train`: 35 bộ (`tpl_0`, `tpl_1`, `tpl_2`)
  - `val`: 7 bộ (`tpl_0`, `tpl_1`, `tpl_2`)
  - `test`: 18 bộ, tách thành `test_seen` (9 bộ trên `tpl_0..tpl_2`) và `test_unseen` (9 bộ trên template chưa thấy `tpl_3`). Trong tập `test` có 14 bộ sạch và 4 bộ có nhãn lỗi (`2 DOC_MISSING`, `1 QTY_MISMATCH`, `1 REQ_MISSING`), tổng 52 chứng từ.
- **Phần cứng thực nghiệm**: Windows 11, Intel Core i5-12450HX (8 nhân / 12 luồng), 24 GB RAM, NVIDIA GeForce RTX 3050 6GB Laptop GPU (CUDA 12.7), Python 3.13.15 (`paddlepaddle==3.0.0`, `paddleocr==2.10.0` CPU, `torch==2.14.1+cu126`, `transformers==5.27.1`).
- **Huấn luyện Phương pháp B (`LayoutLMv3`)**: Fine-tune `microsoft/layoutlmv3-base` trên `train` (35 bộ) và chọn checkpoint theo `eval_f1` trên `val` (7 bộ), `epochs=5`, `batch_size=2`, `lr=5e-5`, `fp16=True`, `seed=42`. Thời gian huấn luyện trên RTX 3050 6GB là `71.59 s`; `eval_loss` giảm từ `0.6469` (epoch 1) xuống `0.0294` (epoch 5), `eval_f1` đạt `0.9970` tại epoch 4–5 (`logs/b_train.json`).

## 2. Example In/Out

Mẫu thực tế từ tập `test`: bộ `set_0024` (`template=tpl_1`, `is_error=False`), chứng từ `invoice` (`data/synth/set_0024/invoice.png`).

- **Đầu vào OCR (PaddleOCR, 34 từ)**:
  ```text
  COMMERCIAL INVOICE Inv #: INV-2026-0024 Issue Date: 2026-11-20 Exporter. Vina Logistics JSC Importer. EuroTrade GmbH Purchase Order: PO-1024 Curr. USD Grand Total: 311.6 DESCRIPTION QTY UNIT UNIT_PRICE AMOUNT Aluminum Bracket 38.0 pcs 8.2 311.6
  ```
- **Ground truth (`invoice.fields`)**:
  ```json
  {"invoice_no": "INV-2026-0024", "issue_date": "2026-11-20", "seller": "Vina Logistics JSC", "buyer": "EuroTrade GmbH", "po_no": "PO-1024", "currency": "USD", "total_amount": 311.6}
  ```
- **Đầu ra Phương pháp B (`LayoutLMv3 + PaddleOCR`)**:
  ```json
  {"invoice_no": "INV-2026-0024", "issue_date": "2026-11-20", "seller": "Vina Logistics JSC", "buyer": "EuroTrade GmbH", "po_no": "PO-1024", "currency": "USD", "total_amount": 311.6}
  ```
  Khớp 7/7 trường với ground truth.
- **Đầu ra Phương pháp A chẩn đoán (`Rule + PaddleOCR`)**:
  ```json
  {"invoice_no": "INV-2026-0024 Issue Date: 2026-11-20", "seller": ". Vina Logistics JSC Importer. EuroTrade GmbH", "po_no": "PO-1024 Curr. USD", "total_amount": 311.6, "issue_date": null, "buyer": null, "currency": null}
  ```
  Trên `tpl_1`, nhiều cặp nhãn–giá trị nằm cùng hàng ngang khiến regex `(.*)$` gộp nhầm nhãn kế tiếp và bỏ sót các trường ở cột bên phải; đồng thời dấu `:` bị OCR nhận thành `.` làm sót ký tự đầu trong chuỗi trích xuất.

## 3. Results

Kết quả lưu trực tiếp trong bảng `evals` (`data/ck15.db`) khi chạy `scripts/compare.py` trên cùng máy thực nghiệm (lần chạy khởi động nạp mô hình tách riêng vào `warmup_ms`).

### 3.1. So sánh trích xuất và phát hiện lỗi trên tập `test` (18 bộ / 52 chứng từ)

| Phương pháp | OCR | Trạng thái | F1 | Precision | Recall | Macro-F1 | Doc Exact | Avg Sim | Null Rate | Err Det Rate (Mode b) | False Alarm | Avg (ms) | Med (ms) | P95 (ms) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | Tesseract | `not_run` | - | - | - | - | - | - | - | - | - | - | - | - |
| B | PaddleOCR | `done` | 0.944 | 0.946 | 0.942 | 0.916 | 61.5% | 0.988 | 0.4% | 75.0% | 14.3% | 2819.8 | 2714.4 | 4960.6 |
| C | PaddleOCR | `not_run` | - | - | - | - | - | - | - | - | - | - | - | - |
| A (chẩn đoán) | PaddleOCR | `done` | 0.614 | 0.729 | 0.531 | 0.583 | 9.6% | 0.617 | 27.1% | 75.0% | 100.0% | 2876.9 | 2755.9 | 4240.1 |

Ghi chú trạng thái `not_run`:
- `A (Tesseract)`: thiếu binary `tesseract.exe` trên máy thực nghiệm.
- `C (PaddleOCR + LLM)`: chưa cấu hình `CK_LLM_PROVIDER`, `CK_LLM_MODEL`, `CK_LLM_KEY` trong `.env`.

### 3.2. Phân tách theo tập `val`, `test_seen` và `test_unseen`

| Tập | Phương pháp | F1 | Macro-F1 | Doc Exact | By Template (F1) | Err Det Rate | False Alarm | Avg (ms) | Warmup (ms) |
|---|---|---|---|---|---|---|---|---|---|
| `val` (7 bộ / 21 doc) | B (`paddle`) | 0.952 | 0.936 | 61.9% | `tpl_0`: 0.944, `tpl_2`: 0.963 | - | 14.3% | 1534.1 | 10520.6 |
| `val` (7 bộ / 21 doc) | A (`paddle`) | 0.584 | 0.570 | 19.0% | `tpl_0`: 0.887, `tpl_2`: 0.050 | - | 100.0% | 1547.3 | 1432.3 |
| `test_seen` (9 bộ / 26 doc) | B (`paddle`) | 0.966 | 0.948 | 69.2% | `tpl_0`: 0.963, `tpl_1`: 0.967, `tpl_2`: 0.963 | 66.7% | 0.0% | 2121.7 | 15748.2 |
| `test_seen` (9 bộ / 26 doc) | A (`paddle`) | 0.297 | 0.301 | 7.7% | `tpl_0`: 0.906, `tpl_1`: 0.046, `tpl_2`: 0.050 | 66.7% | 100.0% | 2793.7 | 1586.4 |
| `test_unseen` (9 bộ / 26 doc) | B (`paddle`) | 0.922 | 0.884 | 53.8% | `tpl_3`: 0.922 | 100.0% | 25.0% | 1483.9 | 10779.2 |
| `test_unseen` (9 bộ / 26 doc) | A (`paddle`) | 0.877 | 0.794 | 11.5% | `tpl_3`: 0.877 | 100.0% | 100.0% | 2981.1 | 1618.1 |

### 3.3. Kiểm tra quy tắc (Chế độ a vs Chế độ b)

- **Chế độ (a) trên ground truth của tập `test`**: `4/4` lỗi chèn được phát hiện (`detection_rate = 100%`, `err_precision = 1.0`, `err_recall = 1.0`, `err_f1 = 1.0`, `false_alarm_rate = 0.0%` trên 14 bộ sạch).
- **Chế độ (b) trên đầu ra Phương pháp B**: `detection_rate = 75.0%` (`err_f1 = 0.667`, `false_alarm_rate = 14.3%`). Bộ kiểm tra phát hiện đúng lỗi thiếu chứng từ và thiếu trường tiêu đề, nhưng bỏ sót lỗi mức dòng hàng và phát sinh báo nhầm khi một số trường văn bản dài bị lệch ký tự sau OCR.
- **So sánh cơ chế A và B**: Phương pháp B dùng đồng thời ngữ cảnh từ, vị trí 2D và đặc trưng ảnh nên đạt F1 `0.966` trên `test_seen` và giữ được `0.922` trên `test_unseen` (`tpl_3`). Phương pháp A phụ thuộc bố cục một cặp nhãn–giá trị mỗi dòng: đạt `0.906` trên `tpl_0` và `0.877` trên `tpl_3` (bố cục một cột), nhưng giảm xuống `0.046–0.050` trên `tpl_1` và `tpl_2` (bố cục nhiều cột trên cùng hàng).

## 4. Limitations

- **Dữ liệu giả lập**: Toàn bộ kết quả đánh giá trên 60 bộ chứng từ giả lập (35/7/18) với 4 template; không thể suy rộng trực tiếp sang chứng từ thực tế có bố cục và nhiễu phức tạp hơn.
- **Trích xuất dòng hàng chưa hoàn thiện ở A và B**: `RuleExtractor` và `LayoutLMv3Extractor` hiện mới trích xuất trường mức chứng từ (`raw_items=[]`), chưa tách bảng dòng hàng (`items`), làm giảm tỷ lệ phát hiện lỗi `QTY_MISMATCH`/`AMT_MISMATCH` ở chế độ (b).
- **Chưa chạy đủ cả 3 phương pháp chuẩn trên tập `test`**:
  - Phương pháp A với Tesseract chưa chạy do máy thực nghiệm chưa cài `tesseract.exe` (mới có số liệu chẩn đoán `A + PaddleOCR`).
  - Phương pháp C (LLM) chưa chạy do thiếu `CK_LLM_PROVIDER`, `CK_LLM_MODEL`, `CK_LLM_KEY` trong `.env`.
- **Frontend build**: Máy thực nghiệm chưa cài `node`/`npm` nên chưa chạy lại `npm run build` từ mã nguồn (thư mục `fe/dist` hiện có từ gói nguồn trước đó).

## 5. Future Improvements

- Cài `tesseract.exe` và cấu hình `CK_LLM_*` để chạy lại `scripts/compare.py --split test` đầy đủ cho cả A (Tesseract), B (LayoutLMv3) và C (LLM) trên cùng điều kiện phần cứng.
- Bổ sung tách bảng dòng hàng (`items`) cho Phương pháp A (dựa trên cột tiêu đề và tọa độ x) và Phương pháp B (gom hàng theo tọa độ y + nhãn BIO cho cột dòng hàng).
- Thử nghiệm dữ liệu nhiều mức nhiễu (`medium`) và nhiều trang PDF hơn để kiểm tra cơ chế cửa sổ trượt của Phương pháp B và độ ổn định của Phương pháp C.
