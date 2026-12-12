# Tiến độ dự án CK15

## HW
- **Máy dev chính (local)**:
  - OS: Microsoft Windows NT 10.0.26100.0 (Windows 11)
  - CPU: 11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz (4 nhân vật lý, 8 luồng)
  - RAM: 16 GB (16,844,550,144 bytes)
  - Disk C trống: ~375.5 GB (403,146,911,744 bytes)
  - GPU: Không có NVIDIA GPU / không có `nvidia-smi` (chỉ CPU)
  - Python: 3.14.7 | Node: v26.13.0 | npm: 11.20.0
- **Máy P8 (Colab / i3)**: chưa chạy

## Tiến độ

### Phase 0: Chuẩn bị
- [x] P0: Kiểm tra phần cứng, xác minh ctv repo (`khanhlinh616`), cấu trúc thư mục, `.gitignore`, `.env.example`, `README.md`, `venv`, `ruff`, `pytest`

### Phase 1: DB (PL A)
- [x] PL-A / DB: Chốt JSON schema 3 loại chứng từ (`be/app/core/schema.py`), `docs/erd.md`, SQLAlchemy models, Alembic migration (`alembic upgrade head` OK), repositories và `test_repo.py` pass

### Phase 2: BE lõi
- [x] FR-05 (norm): Chuẩn hóa giá trị (ngày, số, trọng lượng, số lượng, tiền tệ, chuỗi) trong `be/app/core/norm.py` (`test_norm.py` pass)
- [x] FR-09: Kiểm tra đủ loại chứng từ và trường bắt buộc (`be/app/val/req.py`)
- [x] FR-10: Đối chiếu số lượng giữa các chứng từ (`be/app/val/qty.py`)
- [x] FR-11: Đối chiếu trọng lượng giữa các chứng từ (`be/app/val/wt.py`)
- [x] FR-12: Kiểm tra nội bộ chứng từ và trường định danh chung (`be/app/val/cons.py`)
- [x] FR-13: Ghi nhận và tổng hợp lỗi kiểm tra (`be/app/val/issue.py`, `test_val.py` pass)
- [x] FR-01: Tạo bộ chứng từ và tải chứng từ lên (`be/app/svc/sets.py`, `be/app/api/sets.py`)
- [x] FR-02: Xem danh sách và trạng thái bộ chứng từ (`GET /api/sets`)
- [x] FR-03: Chạy xử lý nền và máy trạng thái (`be/app/svc/pipeline.py`, `POST /api/sets/{id}/runs`)
- [x] FR-14: API xem chứng từ và trường trích xuất (`GET /api/sets/{id}`)
- [x] FR-15: API chỉnh sửa và khôi phục trường thủ công (`PATCH/POST /api/sets/{id}/fields/{fid}`)
- [x] FR-16: API xác nhận, từ chối và mở lại bộ (`POST /api/sets/{id}/decision|reopen`) — `test_api_flow.py` + full suite 18 passed

### Phase 3: FE
- [x] FE Danh sách (FR-01, FR-02): Tạo bộ, tải chứng từ, lọc trạng thái (`fe/src/pages/ListPage.jsx`)
- [x] FE Chi tiết (FR-03, FR-13, FR-14, FR-15, FR-16): Xem ảnh/PDF + bbox, bảng trường, lỗi, sửa, xác nhận/từ chối (`fe/src/pages/DetailPage.jsx`, `scripts/seed.py`, `npm run build` OK)

### Phase 4: Dữ liệu
- [x] FR-17: Sinh bộ chứng từ giả lập kèm ground-truth, bbox, nhiễu (`scripts/gen.py`)
- [x] FR-18: Chèn lỗi có nhãn vào bộ chứng từ và render lại ảnh
- [x] FR-19: Chia tập train, validation, test (`test_seen` + `test_unseen`), `test_gen.py` pass

### Phase 5: Đánh giá
- [x] FR-21: Đánh giá F1 trích xuất và các chỉ số bổ sung (`macro_f1`, `doc_exact_match`, `null_rate`, `avg_similarity`) trong `scripts/eval.py`, `docs/evaluation.md`
- [x] FR-22: Đánh giá tỷ lệ phát hiện lỗi hai chế độ + `err_precision`, `err_recall`, `err_f1`
- [x] FR-23: Đo thời gian xử lý + `p95_ms`, `docs_per_sec` (`test_eval.py` pass)

### Phase 6: OCR + A
- [x] FR-04: OCR chứng từ (`be/app/ocr/{base,tess,paddle}.py`, `test_ocr.py` pass với mock OCR; thiếu binary Tesseract & wheel PaddleOCR trên Python 3.14)
- [x] FR-06: Phương pháp A (`be/app/ext/rules_a.json`, `be/app/ext/a.py`, `test_ext_a.py` pass) — chưa chạy thật trên `val` do thiếu OCR binary/wheel

### Phase 7: C (LLM)
- [x] FR-08: Phương pháp C (`be/app/ext/c.py`, retry N lần, gán bbox, `NOT_IN_OCR`, `test_ext_c.py` pass với LLM mock) — chưa chạy API thật vì thiếu `CK_LLM_*`

### Phase 8: B (LayoutLMv3)
- [x] FR-20: Viết `scripts/train_b.py` (BIO từ bbox ground-truth, train/val, lưu log) và `docs/training.md` — chờ chạy trên Colab GPU
- [x] FR-07: Phương pháp B suy luận + cửa sổ trượt (`be/app/ext/b.py`, `test_ext_b.py` pass) — chờ checkpoint từ Colab

### Phase 9: So sánh, kết
- [x] FR-24: `scripts/compare.py`, trang chỉ xem `fe/src/pages/EvalPage.jsx`, `docs/ai-usage.md` — chờ đủ OCR/key/checkpoint để chạy so sánh thật trên `test`
- [ ] Chạy so sánh thật A, B, C trên cùng tập `test` và hoàn thiện báo cáo kết quả thực nghiệm

## Chặn
- P6 (chạy OCR thật & đánh giá A trên `val`): Thiếu binary `tesseract.exe` trên Windows và `paddlepaddle` chưa có wheel cho Python 3.14 — cần cài Tesseract OCR và dùng Python 3.11/3.12 để chạy PaddleOCR thật.
- P7 (chạy API LLM thật): Chưa cấu hình `CK_LLM_PROVIDER`, `CK_LLM_MODEL`, `CK_LLM_KEY` — cần người dùng chọn provider/model và cấp API key vào `.env`.
- P8 (huấn luyện LayoutLMv3): Máy local không có GPU NVIDIA; cần người dùng chạy `scripts/train_b.py` trên Google Colab (nhánh `p8-train`), lưu checkpoint lên Drive và commit `logs/b_train.json`.

## Kết quả
- (Chưa chạy đánh giá — sẽ cập nhật từ `evals`)
