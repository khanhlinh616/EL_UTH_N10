# Quy ước đánh giá (FR-21, FR-22, FR-23)

## 1. Quy tắc so khớp trường (FR-21)
- **Chuỗi**: so khớp sau chuẩn hóa (`norm_cmp_str`: chữ thường, bỏ dấu câu, gộp khoảng trắng).
- **Số / trọng lượng**: quy về `float` (trọng lượng đã quy về `kg`), khớp khi `abs(pred - gt) <= 1e-3`.
- **Ngày**: chuẩn hóa ISO 8601 (`YYYY-MM-DD`) và so khớp chính xác.
- **Dòng hàng**: ghép theo `norm_cmp_str(description)`; nếu không có mô tả thì ghép theo `row_idx`.
- **TP / FP / FN**:
  - `TP`: `pred != null` và khớp `gt` (`gt != null`).
  - `FP`: `pred != null` nhưng sai, hoặc `gt == null`.
  - `FN`: `gt != null` nhưng `pred == null` hoặc sai.
- **Chỉ số trích xuất bổ sung**:
  - `macro_f1`: trung bình F1 theo từng trường (`by_field`), tránh bị trường phổ biến lấn át.
  - `doc_exact_match`: tỷ lệ chứng từ đúng toàn bộ trường.
  - `null_rate`: tỷ lệ trường ground-truth khác `null` bị dự đoán là `null` (bỏ sót).
  - `avg_similarity`: độ tương đồng chuỗi trung bình (`1 - normalized Levenshtein`) trên các trường ground-truth khác `null`.
- Báo cáo tách riêng `test_seen` và `test_unseen` (template chưa thấy khi train).

## 2. Đánh giá phát hiện lỗi (FR-22)
- **Chế độ (a)** trên ground-truth: đo độ chính xác của bộ quy tắc `val/*`.
- **Chế độ (b)** trên đầu ra trích xuất: đo cả quy trình (OCR + trích xuất + kiểm tra).
- Một lỗi chèn được tính là phát hiện khi có lỗi cùng `rule_code` và đúng `doc_type` (và `field_key` nếu có).
- `false_alarm_rate`: số bộ sạch có ít nhất 1 lỗi mức `error` chia tổng số bộ sạch.
- `err_precision`, `err_recall`, `err_f1`: Precision, Recall, F1 của phát hiện lỗi (so số lỗi chèn phát hiện được với số lỗi phát sinh không khớp nhãn).

## 3. Đo thời gian xử lý (FR-23)
- Đo thời gian thực (wall-clock, ms) cho từng bước (`ocr_ms`, `ext_ms`, `val_ms`, `total_ms`).
- Thống kê gồm: `avg_ms`, `med_ms`, `p95_ms` (phân vị 95), `min_ms`, `max_ms`, `docs_per_sec` (thông lượng tài liệu/giây).
- Lần chạy khởi động (nạp mô hình) tách riêng, không tính vào thống kê trung bình/trung vị.
- Lưu kèm cấu hình, seed và thông tin phần cứng vào bảng `evals`.

## Bảng so sánh phương pháp
<!-- EVAL_TABLE_START -->
| Phương pháp | OCR | Tập | F1 | Precision | Recall | Phát hiện lỗi | TB (ms) | Trạng thái |
|---|---|---|---:|---:|---:|---:|---:|---|
| A | tesseract | test_unseen | 0.149 | 0.226 | 0.112 | 100.0% | 325.0 | Đã chạy |
| B | paddle | test_unseen | 0.000 | 0.000 | 0.000 | 0.0% | - | Đã chạy |
| C | paddle | test_unseen | 0.000 | 0.000 | 0.000 | 0.0% | - | Đã chạy |
<!-- EVAL_TABLE_END -->
