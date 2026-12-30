# Nội dung làm Slide báo cáo dự án — CargoLens (CK15)

> Tài liệu tóm tắt **21 slide** đồng bộ 100% với `docs/slides.html`, `CK15_Dac_ta_yeu_cau.docx`, `be/app/core/schema.py`, `logs/b_train.json` và `data/ck15.db`. Có thể copy trực tiếp sang **PowerPoint / Google Slides / Canva**.

---

## Slide 1 — Trang bìa
- **Tiêu đề:** CargoLens
- **Phụ đề:** Trích xuất tự động & Kiểm tra chéo chứng từ xuất nhập khẩu (Invoice · Packing List · Bill of Lading)
- **Đề tài:** CK15 — Nhóm EL_UTH_N10
- **4 KPI nổi bật:**
  - **3 thuật toán:** `A · B · C` (Rule · LayoutLMv3 · LLM)
  - **F1 tập `test` (B):** `0.944` (`val_f1: 0.997` · `tpl_3 unseen: 0.922`)
  - **Bắt lỗi chéo (GT):** `100%` (11 quy tắc · 0% báo nhầm)
  - **Kiểm thử tự động:** `56 / 56` (`pytest passed` · `ruff` 0 lỗi)

---

## Slide 2 — Yêu cầu đề bài CK15 (1/4): Mục tiêu, Phạm vi & Câu hỏi nghiên cứu
- **Mục tiêu đề tài:**
  - Giảm nhập liệu thủ công khi xử lý bộ chứng từ logistics số.
  - Tự động phát hiện trường thiếu hoặc sai lệch giữa các chứng từ.
  - Hỗ trợ người dùng xem trường trích xuất, xem lỗi, sửa tay và xác nhận trên web.
- **Câu hỏi trọng tâm của đề:** *“Thuật toán đó hơn thuật toán khác ở điểm nào?”* → Bắt buộc chạy nhiều phương pháp trên cùng tập dữ liệu và cùng bộ chỉ số để so sánh.
- **Phạm vi & Đối tượng sử dụng:**

| Hạng mục | Nội dung theo đặc tả CK15 |
|---|---|
| Đầu vào | Hóa đơn (`Invoice`), Phiếu đóng gói (`Packing List`), Vận đơn (`B/L`) — PDF/ảnh giả lập hoặc ẩn danh |
| Công nghệ lõi | OCR + mô hình NLP/LLM trích xuất theo `schema` + bộ quy tắc kiểm tra chéo |
| Người dùng | Tải bộ chứng từ, chạy xử lý, xem trường/lỗi, sửa tay và xác nhận trên **Giao diện Web** |
| Người phát triển | Sinh dữ liệu, chèn lỗi có nhãn, huấn luyện mô hình B, đánh giá & so sánh bằng **Script CLI** |

---

## Slide 3 — Yêu cầu đề bài CK15 (2/4): Bài toán 1 — Trích xuất thông tin có cấu trúc (`FR-04 – FR-08`)
- **Đầu vào:** PDF có lớp chữ (đọc thẳng bằng `PyMuPDF`), ảnh PNG/JPG & PDF scan (`OCR`), đa template (1 cột / 2 cột), nhiễu `light`.
- **Hợp đồng đầu ra chung (`ExtractedDoc`):**
  - Trường header: `key`, `val_raw`, `val_norm`, `conf`, `bbox`.
  - Bảng dòng hàng: `items` (`row_idx` + các cột số lượng, giá, trọng lượng).
  - Lưu bất biến `val_model` (máy đọc) tách riêng với `val_cur` (người dùng sửa).
- **Chuẩn hóa & Kiểm soát lỗi:** ngày về ISO `YYYY-MM-DD`, trọng lượng về `kg` (`g/lb/MT → kg`), gắn cờ `NOT_DOC` nếu trích được `< 50%` trường bắt buộc, `NOT_IN_OCR` nếu LLM bịa chữ.

| Mã FR | Chức năng bắt buộc | Hiện thực trong dự án | Trạng thái |
|---|---|---|---|
| `FR-04` | OCR chứng từ (chữ + tọa độ `bbox`) | PyMuPDF · Tesseract 5.5 · PaddleOCR 2.10 | Đạt |
| `FR-05` | Hợp đồng đầu ra chung `ExtractedDoc` | Pydantic schema dùng chung cho A, B, C | Đạt |
| `FR-06` | Phương pháp A (baseline không học sâu) | Tesseract / PaddleOCR + Regex + Spatial table parser | Đạt |
| `FR-07` | Phương pháp B (LayoutLMv3 fine-tune) | `microsoft/layoutlmv3-base` (BIO token tagging) | Đạt |
| `FR-08` | Phương pháp C (LLM xuất JSON theo schema) | Google `gemini-3.5-flash` + JSON Schema + retry | Đạt |

---

## Slide 4 — Yêu cầu đề bài CK15 (3/4): Bài toán 2 — Kiểm tra tính đầy đủ & Đối chiếu chéo (`FR-09 – FR-13`)
- **`FR-09` · Đủ chứng từ & trường bắt buộc:** báo `DOC_MISSING` nếu thiếu file; `REQ_MISSING` nếu trường/bảng bắt buộc trống.
- **`FR-10` · Đối chiếu số lượng & đơn vị:** so khớp `qty` / `total_qty` / `total_packages` (`QTY_MISMATCH`, cảnh báo `UNIT_MISMATCH`).
- **`FR-11` · Đối chiếu trọng lượng (`kg`):** kiểm tra `Net ≤ Gross` và khớp `Gross` giữa PL ↔ B/L, dung sai `max(0.5 kg, 1%)` (`WT_MISMATCH`).
- **`FR-12 – FR-13` · Kiểm tra nội bộ & Lưu vết lỗi:** phép tính tiền (`AMT_`, `TOTAL_MISMATCH`, dung sai `0.01`), định dạng (`FORMAT_INVALID`), mã định danh (`ID_MISMATCH`), cảnh báo `UNCOMPARED` khi thiếu 1 vế.
- **Gợi ý hình vẽ:** Sơ đồ tam giác đối chiếu giữa **Invoice ↔ Packing List ↔ Bill of Lading**.

---

## Slide 5 — Yêu cầu đề bài CK15 (4/4): Tiêu chí đánh giá & 2 luồng vận hành
- **3 chỉ số so sánh bắt buộc:**
  1. `F1 trích xuất` (mở rộng: `Macro-F1`, `Exact Match`, `Null Rate`, `val_f1`)
  2. `Tỷ lệ phát hiện lỗi` — chế độ (a) trên GT, chế độ (b) đầu-cuối (mở rộng: `False Alarm`, `Err-F1`)
  3. `Thời gian xử lý` (`avg / med / p95 ms`, tách riêng `warmup_ms`)
- **3 cấu hình bắt buộc:**
  - **A:** `Tesseract` + regex & rule *(baseline, không học sâu)*
  - **B:** `PaddleOCR` + `LayoutLMv3` fine-tune *(có huấn luyện)*
  - **C:** `PaddleOCR` + `LLM` xuất JSON theo schema *(không huấn luyện)*
- **2 luồng vận hành:**
  - **Luồng Web:** Tạo bộ & tải file → Chọn A/B/C → OCR → Trích xuất → Kiểm tra → Sửa tay (tự kiểm lại) → Xác nhận / Từ chối.
  - **Luồng Script:** Sinh dữ liệu (`gen.py`) → Chèn lỗi có nhãn → Chia train/val/test → Train B (`train_b.py`) → Đánh giá & So sánh.

---

## Slide 6 — Hệ thống xử lý những trường gì?
- Tổng cộng: **19 tên trường header duy nhất (27 vị trí)**, **2 bảng dòng hàng (`items`)** và **11 mã quy tắc**.
- **Invoice (7 trường, 6 bắt buộc):** `invoice_no*`, `issue_date*`, `seller*`, `buyer*`, `po_no`, `currency*`, `total_amount*`.
  - Bảng hàng (5 cột): `description`, `qty`, `unit`, `unit_price`, `amount`.
- **Packing List (10 trường, 8 bắt buộc):** `packing_list_no*`, `issue_date*`, `invoice_no`, `po_no`, `shipper*`, `consignee*`, `total_packages*`, `total_qty*`, `total_net_wt*`, `total_gross_wt*`.
  - Bảng hàng (5 cột): `description`, `qty`, `packages`, `net_wt`, `gross_wt`.
- **Bill of Lading (10 trường, 8 bắt buộc):** `bl_no*`, `issue_date*`, `shipper*`, `consignee*`, `port_loading*`, `port_discharge*`, `vessel_voyage`, `goods_desc`, `total_packages*`, `total_gross_wt*`.
  - Không có bảng dòng hàng.
- **11 mã lỗi (`8 error`, `3 warning`):**
  - *Error:* `DOC_MISSING`, `REQ_MISSING`, `QTY_MISMATCH`, `WT_MISMATCH`, `AMT_MISMATCH`, `TOTAL_MISMATCH`, `FORMAT_INVALID`, `ID_MISMATCH`.
  - *Warning:* `UNIT_MISMATCH`, `NOT_IN_OCR`, `UNCOMPARED`.

---

## Slide 7 — Lựa chọn thuật toán & Vì sao chọn?
- **A · Rule-based (`Baseline`):**
  - *Vì sao chọn?* Làm mốc cơ sở đơn giản, dễ kiểm chứng, chạy tức thời khi không có GPU/API.
  - *Giải quyết được:* mẫu 1 cột chuẩn, PDF có lớp chữ, tách nhanh bảng dòng hàng, chuẩn hóa ngày/số/đơn vị.
- **B · LayoutLMv3-base (`Microsoft Research, 2022`):**
  - *Vì sao chọn?* Kết hợp **chữ + tọa độ 2D + ảnh** — khắc phục trực tiếp điểm yếu của Regex trên chứng từ 2 cột & mẫu lạ.
  - *Giải quyết được:* F1 cao nhất trên tập `test` (`0.944`), giữ `0.922` trên `tpl_3` unseen, chạy **offline bảo mật**.
- **C · Gemini 3.5 Flash (`Google · LLM API`):**
  - *Vì sao chọn?* Đại diện thế hệ **Zero-shot LLM**, không cần gán nhãn/GPU train, có Free Tier thử nghiệm.
  - *Giải quyết được:* đọc hiểu ngữ cảnh tốt nhất trên mẫu lạ ngoài tập train (`6/6` trường + `3/3` dòng `set3_inv.pdf`).

---

## Slide 8 — Mô hình A: Rule-based (Không huấn luyện)
- **Quy trình 4 bước:** Từ điển nhãn Anh/Việt (`rules.yaml`) → dò giá trị bên phải/bên dưới theo tọa độ → tách bảng dòng hàng (ưu tiên cụm nhiều từ như `unit price` trước `unit`) → chuẩn hóa.
- **Điểm mạnh:** cực nhanh (`0.05–0.10 s` PDF chữ; `247 ms` Tesseract), `tpl_0 = 0.906` (PaddleOCR), miễn phí, offline 100%.
- **Hạn chế:** sụp xuống `0.046–0.050` trên mẫu 2 cột ngang (`tpl_1, tpl_2`); phụ thuộc nặng vào OCR (`Tesseract F1 = 0.185`).
- **Dữ liệu biểu đồ A (F1 từng trường tập `test`):**

| Trường | A + PaddleOCR | A + Tesseract |
|---|---:|---:|
| `total_amount` | `0.971` | `0.000` |
| `total_gross_wt` | `0.764` | `0.000` |
| `issue_date` | `0.753` | `0.615` |
| `buyer` | `0.733` | `0.629` |
| `total_net_wt` | `0.710` | `0.000` |
| `po_no` | `0.645` | `0.167` |
| `total_qty` | `0.621` | `0.000` |
| `total_packages` | `0.618` | `0.000` |
| `invoice_no` | `0.481` | `0.000` |
| `bl_no` | `0.240` | `0.000` |

---

## Slide 9 — Mô hình B: LayoutLMv3-base (Fine-tune có giám sát)
- **Duy nhất mô hình cần huấn luyện:** `train=35 bộ / val=7 bộ`, `epochs=5`, `batch_size=2`, `lr=5e-5`, `fp16=True`, `seed=42`, GPU **RTX 3050 6GB** (`71.59 s`).
- **Dữ liệu biểu đồ B (`logs/b_train.json` — vẽ 2 đường `val_f1` & `eval_loss`):**

| Epoch | `eval_f1` (`val_f1`) | `eval_loss` |
|---:|---:|---:|
| 1 | `0.5403` | `0.6469` |
| 2 | `0.8657` | `0.1820` |
| 3 | `0.9851` | `0.0605` |
| 4 | `0.9970` | `0.0334` |
| 5 | `0.9970` | `0.0294` |

- **Điểm mạnh:** đạt **F1 = 1.000** trên **13/19 trường** tập `test`, giữ `0.922` trên `tpl_3` unseen, chạy offline.
- **Hạn chế:** cần GPU khi train; bảng dòng hàng tách bằng parser không gian; 4 trường thấp nhất trên tập `test`: `vessel_voyage (0.062)`, `port_loading (0.750)`, `seller (0.778)`, `port_discharge (0.903)`.

---

## Slide 10 — Mô hình C: Gemini 3.5 Flash (Zero-shot API)
- **Quy trình 4 bước (không train):** gửi văn bản OCR + prompt → ép JSON (`response_mime_type="application/json"`, `thinking_level="low"`) → retry + trần `CK_LLM_DAILY_MAX` → hậu kiểm `NOT_IN_OCR`.
- **Điểm mạnh:** không cần train, hiểu mẫu lạ tốt nhất (`6/6` trường + `3/3` dòng hàng trên `set3_inv.pdf`).
- **Hạn chế:** chậm (TB `~79.0 s`), gửi text lên Cloud, giới hạn **Free Tier (~20 req/ngày)**, lỗi `503` (4/9 lần chạy trong DB). Batch 52 ảnh hiện `not_run`.
- **Dữ liệu biểu đồ C (5 lần chạy `done` của riêng C trong `data/ck15.db`):**

| Lần chạy | Tổng thời gian (s) |
|---|---:|
| `Run #14` | `74.8 s` |
| `Run #15` | `137.0 s` |
| `Run #18` | `84.0 s` |
| `Run #23` | `18.0 s` |
| `Run #27` | `81.3 s` |

- **Trung bình:** `~79.0 s` · **Kiểm tra chéo:** `3.5–8.7 ms`.

---

## Slide 11 — Luồng chạy hệ thống (Pipeline 4 bước) & Công nghệ
1. **Tải chứng từ:** tối đa 3 file (`PDF/PNG/JPG`), kiểm định dạng & dung lượng, xác thực `JWT Bearer`.
2. **Đọc chữ (OCR):** PDF có chữ → `PyMuPDF`; ảnh/scan → `Tesseract 5.5` / `PaddleOCR 2.10`; lưu cache `ocr_json` trong DB.
3. **Trích xuất (A / B / C):** chuẩn hóa ngày/số/`kg`, tách `val_model` và `val_cur`; `< 50%` trường bắt buộc → `NOT_DOC`.
4. **Kiểm & Duyệt web:** chạy 11 quy tắc chéo, sửa tay kèm khung `bbox`, Xác nhận / Từ chối / Mở lại.
- **Stack chính:** `FastAPI`, `SQLAlchemy`, `Alembic`, `SQLite/PostgreSQL`, `React/Vite`, `PyTorch/HuggingFace`, `google-genai`, `bcrypt/PyJWT`, `Docker/Caddy`.

---

## Slide 12 — Trước và Sau khi áp dụng CargoLens
- **Đối chiếu quy trình:**

| Khía cạnh | Trước (Thủ công) | Sau (CargoLens) |
|---|---|---|
| Đọc 3 chứng từ | Mở 3 file rời rạc, nhập tay | Tự động trích xuất 19 trường + bảng hàng |
| Đối chiếu chéo | Dò mắt từng số → dễ sót | 11 quy tắc (`3.5–8.7 ms`), bắt 100% lỗi GT |
| Kiểm chứng gốc | Tự tìm dòng trên PDF | Bấm trường → tự khoanh khung `bbox` |
| Lịch sử & Quyền | Không rõ ai sửa gì | Tách `val_model`/`val_cur`, đăng nhập JWT |
| Đo lường AI | Cảm tính | Đủ `F1 · val_f1 · Err-F1 · tốc độ · token` |

- **Ví dụ thực tế `set_0024` (`tpl_1`, 2 cột):**
  - Rule cũ (A): **1/7 đúng** (dính chữ `Issue Date`, `Importer`, `Curr. USD`; sót `issue_date`, `buyer`, `currency`; chỉ đúng `total_amount = 311.6`).
  - LayoutLMv3 (B): **7/7 đúng** (`INV-2026-0024`, `2026-11-20`, `Vina Logistics JSC`, `EuroTrade GmbH`, `PO-1024`, `USD`, `311.6`).

---

## Slide 13 — Dữ liệu thực nghiệm & Quy ước chỉ số đánh giá
- **Dữ liệu giả lập (`scripts/gen.py`):** `seed=42`, nhiễu `light`, `error_rate=0.3`, ảnh `900×1100 px`, **60 bộ / 178 ảnh / 260 dòng hàng**, **4 template**, 8 công ty, 7 cảng, 5 mặt hàng.

| Tập | Bộ | Ảnh | Template | Lỗi chèn |
|---|---:|---:|---|---|
| `train` | 35 | 105 | `tpl_0, 1, 2` | 10 bộ lỗi |
| `val` | 7 | 21 | `tpl_0, 2` | 0 lỗi |
| `test_seen` | 9 | 26 | `tpl_0, 1, 2` | 1 DOC · 1 QTY · 1 REQ |
| `test_unseen` | 9 | 26 | `tpl_3` (lạ) | 1 `DOC_MISSING` |

- **Ý nghĩa chỉ số:**
  - `val_f1`: F1 trên tập `val` (dùng chọn checkpoint tốt nhất khi train B).
  - `Precision / Recall / F1`: độ chuẩn xác, độ phủ, trung bình điều hòa (`micro`).
  - `Macro-F1`: trung bình F1 theo từng trường.
  - `Exact Match`: % chứng từ đúng toàn bộ trường.
  - `Null Rate ↓`: % trường ground-truth bị bỏ sót (`null`).
  - `Err-Det / FA ↓ / Err-F1`: bắt lỗi chèn, báo nhầm bộ sạch, F1 phát hiện lỗi.

---

## Slide 14 — Biểu đồ 1: `val_f1` & So sánh `val · test_seen · test_unseen`
- Khi train (GT token), `val_f1` của B = **`0.997`**. Khi chạy end-to-end qua PaddleOCR thực tế:

| Tập | Phương pháp | F1 | Precision | Recall | FA ↓ |
|---|---|---:|---:|---:|---:|
| `val` (7 bộ) | B (PaddleOCR) | `0.952` | `0.952` | `0.952` | `14.3%` |
| `val` (7 bộ) | A (PaddleOCR)* | `0.584` | `0.678` | `0.513` | `100.0%` |
| `test_seen` (9 bộ) | B (PaddleOCR) | `0.966` | `0.966` | `0.966` | `0.0%` |
| `test_seen` (9 bộ) | A (PaddleOCR)* | `0.297` | `0.409` | `0.233` | `100.0%` |
| `test_unseen` (9 bộ) | B (PaddleOCR) | `0.922` | `0.926` | `0.918` | `25.0%` |
| `test_unseen` (9 bộ) | A (PaddleOCR)* | `0.877` | `0.932` | `0.828` | `100.0%` |

- **Kết luận:** B không bị overfitting (từ `test_seen 0.966` sang `tpl_3 unseen 0.922`, giảm chỉ `0.044`).

---

## Slide 15 — Biểu đồ 2: Tổng quan tập `test` (`F1 / P / R / Macro-F1`)

| Phương pháp | Trạng thái | F1 | Precision | Recall | Macro-F1 |
|---|---|---:|---:|---:|---:|
| **B (PaddleOCR)** | `done` | `0.944` | `0.946` | `0.942` | `0.916` |
| **A (PaddleOCR)\*** | `done` | `0.614` | `0.729` | `0.531` | `0.583` |
| **A (Tesseract)** | `done` | `0.185` | `0.274` | `0.140` | `0.145` |
| **C (Gemini API)** | `not_run` | `-` | `-` | `-` | `-` |

*\* A dùng PaddleOCR để cô lập riêng hiệu năng của bộ rule so với B trên cùng OCR.*

---

## Slide 16 — Biểu đồ 3 & 4: F1 theo Template & Loại chứng từ
- **Theo Template (`Biểu đồ 3`):**

| Template | B (Paddle) | A (Paddle)* | A (Tesseract) |
|---|---:|---:|---:|
| `tpl_0` (1 cột) | `0.963` | `0.906` | `0.169` |
| `tpl_1` (2 cột) | `0.967` | `0.046` | `0.281` |
| `tpl_2` (2 cột) | `0.963` | `0.050` | `0.167` |
| `tpl_3` (unseen) | `0.922` | `0.877` | `0.123` |

- **Theo Loại chứng từ (`Biểu đồ 4`):**

| Loại chứng từ | B (Paddle) | A (Paddle)* | A (Tesseract) |
|---|---:|---:|---:|
| Invoice | `0.960` | `0.634` | `0.247` |
| Packing List | `0.997` | `0.642` | `0.128` |
| Bill of Lading | `0.871` | `0.567` | `0.198` |

---

## Slide 17 — Biểu đồ 5 & 6: Chất lượng trích xuất & Bắt lỗi chéo
- **Chất lượng trích xuất (`Biểu đồ 5`):**

| Phương pháp | Exact Match ↑ | Tương đồng ↑ | Null Rate ↓ |
|---|---:|---:|---:|
| B (Paddle) | `61.5%` | `98.8%` | `0.4%` |
| A (Paddle)* | `9.6%` | `61.7%` | `27.1%` |
| A (Tesseract) | `0.0%` | `38.9%` | `49.0%` |

- **Hiệu quả bắt lỗi chéo (`Biểu đồ 6`):**

| Chế độ / PP | Bắt lỗi ↑ | Báo nhầm (FA) ↓ | Err-F1 ↑ |
|---|---:|---:|---:|
| GT Mode (a) | `100.0%` | `0.0%` | `100.0%` |
| B (Paddle) | `75.0%` | `14.3%` | `66.7%` |
| A (Paddle)* | `75.0%` | `100.0%` | `5.4%` |
| A (Tesseract) | `75.0%` | `100.0%` | `1.5%` |

---

## Slide 18 — Biểu đồ 7 & 8: Tốc độ xử lý & Thông lượng
- **Batch `evals` (đã tách warmup, `Biểu đồ 7`):**

| Phương pháp | TB (`avg`) | Trung vị (`med`) | P95 | Thông lượng |
|---|---:|---:|---:|---:|
| A (Tesseract) | `247.0 ms` | `234.8 ms` | `344.9 ms` | `4.05 doc/s` |
| B (PaddleOCR) | `2,819.8 ms` | `2,714.4 ms` | `4,960.6 ms` | `0.35 doc/s` |
| A (PaddleOCR)* | `2,876.9 ms` | `2,755.9 ms` | `4,240.1 ms` | `0.35 doc/s` |

- **Thực tế 1 PDF (`set3_inv.pdf`, `Biểu đồ 8`):**
  - `A · Rule (PyMuPDF)`: `0.05–0.10 s` (3/3 dòng hàng)
  - `B · LayoutLMv3 (CPU)`: `5.90–9.63 s` (3/3 dòng hàng, offline)
  - `C · Gemini 3.5 Flash (API)`: `18–137 s` (TB `~79 s`, 6/6 trường + 3/3 dòng)

---

## Slide 19 — Biểu đồ 9: So sánh lượng Token (`Input / Output`)
- Trên cùng chứng từ **`set3_inv.pdf`** (`90` từ OCR, `530` ký tự, theo công thức `scripts/compare.py`):

| Phương pháp | Input | Output | Tổng | Tỷ lệ | Chi phí |
|---|---:|---:|---:|---:|---|
| A · Rule (`run #29`) | `90` | `18` | **`108`** | `1.0×` | Offline · `$0` |
| B · LayoutLMv3 (`run #17`) | `142` | `16` | **`158`** | `1.5×` | Offline · `$0` |
| C · Gemini 3.5 (`run #18`) | `220` | `72` | **`292`** | `2.7×` | API Quota |

- **Batch `evals` (52 ảnh tập `test`):** `A + Tesseract` đã lưu `43.0` in + `13.7` out = **`56.7 tok/ảnh`** (tổng **`2,947 token`**). `B/A (PaddleOCR)` chạy trước khi thêm log token nên chưa có trường `tokens` trong DB.

---

## Slide 20 — Biểu đồ 10: So sánh trực diện A · B · C

| Tiêu chí | A · Rule | B · LayoutLMv3 | C · Gemini 3.5 |
|---|---|---|---|
| Huấn luyện | Không train | **Fine-tune 5 ep** | Zero-shot API |
| F1 tập `test` | `0.614* / 0.185` | **`0.944 ★`** (`0.922` lạ) | `not_run` (quota) |
| Mẫu lạ (`set3_inv.pdf`) | `3/6 + 3 dòng` | `3/6 + 3 dòng` | **`6/6 + 3 dòng ★`** |
| Tốc độ 1 PDF | **`0.05–0.10 s ★`** | `5.90–9.63 s` (CPU) | `18–137 s` (TB `~79 s`) |
| Token (`set3_inv.pdf`) | **`108 tok ★`** | `158 tok` | `292 tok` (quota) |
| Bảo mật & Chi phí | Offline · `$0` | Offline · `$0` | Cloud · Quota |

- **Điểm cột thang 0–100 (gợi ý vẽ biểu đồ cột nhóm):**
  - `Tốc độ`: A `100` · B `55` · C `20`
  - `F1 test*`: A `61` · B `94` · C `85*` *(ước tính định tính)*
  - `Mẫu lạ`: A `35` · B `72` · C `100`
  - `Bảo mật`: A `100` · B `100` · C `25`
  - `Tiết kiệm`: A `100` · B `92` · C `35`
- **Khuyến nghị (Hybrid):** `1. A / B offline` → `2. Tin cậy thấp / mẫu lạ?` → `3. Gọi C (Gemini)`.

---

## Slide 21 — Hạn chế, Hướng phát triển & Tổng kết (Q&A)
- **Hạn chế hiện tại:**
  1. Dữ liệu đánh giá còn nhỏ (**60 bộ giả lập**, nhiễu `light`).
  2. Tách bảng dòng hàng của B hiện dùng parser không gian (chưa train nhãn BIO trực tiếp cho ô bảng).
  3. Chưa chạy đủ batch `C (Gemini API)` trên tập `test` (quota Free Tier ~20 req/ngày); `vessel_voyage` của B còn thấp (`0.062`).
  4. Chưa chạy container Docker để đo RAM đỉnh thực tế (D5).
- **Hướng phát triển tiếp theo:**
  1. Mở rộng benchmark lên **150–200 bộ**, nhiều mẫu lạ & nhiễu `medium`, chạy đủ A/B/C.
  2. Huấn luyện nhãn BIO mức ô bảng cho B & bổ sung dữ liệu `vessel_voyage`.
  3. Xây dựng **pipeline Hybrid** (A/B nhanh offline + fallback sang C khi độ tin cậy thấp).
  4. Triển khai VPS thực tế (≥ 2 vCPU / 4 GB RAM) & đo RAM đỉnh container.
- **4 KPI chốt:** Kiểm tra chéo (GT) `100%` · F1 tập `test` (B) `0.944` · Tốc độ A (Tess) `247 ms` · Kiểm thử `56 / 56`.
