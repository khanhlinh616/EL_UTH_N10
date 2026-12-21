# Tiến độ dự án CargoLens

## Monitor Workflow

```mermaid
flowchart LR
    U["Upload PDF/Ảnh (FR-01)"] --> VFILE["Kiểm tra định dạng & dung lượng"]
    VFILE -->|Hợp lệ| PDFTXT{"PDF có lớp chữ?"}
    PDFTXT -->|Có| TEXT["Đọc trực tiếp PyMuPDF"]
    PDFTXT -->|Không / Ảnh| OCR["Tesseract / PaddleOCR (FR-04)"]
    TEXT --> EXT["Trích xuất A / B / C (FR-05..08)"]
    OCR --> EXT
    EXT -->|< 50% trường chính| NOTDOC["Báo lỗi NOT_DOC"]
    EXT -->|Đủ trường chính| VAL["Kiểm tra FR-09..12 (req, qty, wt, cons)"]
    VAL --> ISSUES["Ghi nhận lỗi & UNCOMPARED (FR-13)"]
    ISSUES --> REV["Xem / Sửa / Xác nhận trên Web (FR-14..16)"]
    REV --> EVAL["Đánh giá & Biểu đồ evals (FR-21..24)"]
```

## HW
- **Máy dev chính (local)**:
  - OS: Microsoft Windows NT 10.0.26100.0 (Windows 11)
  - CPU: 11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz (4 nhân vật lý, 8 luồng)
  - RAM: 16 GB (16,844,550,144 bytes)
  - Disk C trống: ~375.5 GB (403,146,911,744 bytes)
  - GPU: Không có NVIDIA GPU / không có `nvidia-smi` (chỉ CPU)
  - Python: 3.14.7 | Node: v26.13.0 | npm: 11.20.0
- **Máy P8 (Colab / i3)**: chưa chạy trên Colab; đã huấn luyện và suy luận trực tiếp trên máy thực nghiệm có GPU dưới đây.
- **Máy thực nghiệm mới (local GPU)**:
  - OS: Microsoft Windows NT 10.0.22621.0 (Windows 11)
  - CPU: 12th Gen Intel(R) Core(TM) i5-12450HX (8 nhân vật lý, 12 luồng)
  - RAM: ~24 GB (25,463,480,320 bytes)
  - Disk C trống: ~11.3 GB sau khi cài `torch`/`paddle`/checkpoint (~21.4 GB ban đầu); Disk D trống: ~119.1 GB
  - GPU: NVIDIA GeForce RTX 3050 6GB Laptop GPU (6144 MiB VRAM, Driver 566.50, CUDA 12.7)
  - Python: 3.13.15 (`.venv`: `torch==2.14.1+cu126`, `transformers==5.27.1`, `paddlepaddle==3.0.0`, `paddleocr==2.10.0`) | Node/npm: chưa cài | `tesseract`: chưa cài
  - `.env`: đã tạo từ `.env.example`; `CK_LLM_PROVIDER`, `CK_LLM_MODEL`, `CK_LLM_KEY` đang trống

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
- [x] FR-04: OCR chứng từ (`be/app/ocr/{base,tess,paddle}.py`, `test_ocr.py` pass) — PaddleOCR 2.10.0 (`paddlepaddle==3.0.0`) đã cài và chạy thật trên máy mới; vẫn thiếu binary `tesseract.exe`
- [x] FR-06: Phương pháp A (`be/app/ext/rules_a.json`, `be/app/ext/a.py`, `test_ext_a.py` pass) — chưa chạy A+Tesseract trên `val` do thiếu `tesseract.exe`; đã chạy chẩn đoán A+PaddleOCR trên `val` (`F1 = 0.584`) và `test` (`F1 = 0.614`)

### Phase 7: C (LLM)
- [x] FR-08: Phương pháp C (`be/app/ext/c.py`, retry N lần, gán bbox, `NOT_IN_OCR`, `test_ext_c.py` pass với LLM mock) — chưa chạy API thật vì thiếu `CK_LLM_*`

### Phase 8: B (LayoutLMv3)
- [x] FR-20: Huấn luyện `scripts/train_b.py` trên RTX 3050 6GB GPU (`logs/b_train.json`, `train_time_sec=71.59s`, `eval_f1=0.9970` tại epoch 4–5, `data/ckpt/layoutlmv3/best`)
- [x] FR-07: Phương pháp B suy luận + cửa sổ trượt (`be/app/ext/b.py`, `test_ext_b.py` pass) — đã chạy suy luận thật trên `val` (`F1 = 0.952`) và `test` (`F1 = 0.944`)

### Phase 9: So sánh, kết
- [x] FR-24: `scripts/compare.py`, trang chỉ xem `fe/src/pages/EvalPage.jsx`, `docs/ai-usage.md`, `docs/report.md` — đã chạy `compare.py` trên `test`/`test_seen`/`test_unseen` cho B và A+PaddleOCR (`A+Tesseract` và `C` ở trạng thái `not_run`)
- [ ] Chạy đủ A+Tesseract và C khi có `tesseract.exe` + `CK_LLM_*`, build lại FE khi có Node/npm, và commit/push sau khi được cấp quyền cộng tác viên GitHub

### Sửa lỗi & Tổng quát hóa (F1–F4)
- [x] F1: Bỏ trang/route FE và API `/api/evals`, `scripts/eval.py` ghi bảng vào `docs/evaluation.md`
- [x] F2: Sửa `FileResponse` trả `content_disposition_type="inline"` kèm `Content-Type` đúng, không tải về khi xem trước
- [x] F3: Gom mã lỗi tiếng Việt `(message, fix)` ở `be/app/core/errors.py`, API trả `{code, message, fix}`, FE hiện đủ và khóa nút khi thiếu Tesseract/CKPT/LLM key (`/api/capabilities`)
- [x] F4: Khắc phục "luôn 0 lỗi" — nguyên nhân đứt ở tầng OCR/Ext (`a.py` trước đây trả `raw_items=[]` và chỉ khớp cùng dòng, bỏ qua PDF text layer) và tầng Val (`req.py` bỏ qua khi `items=[]`, `qty.py`/`wt.py` im lặng khi trường `null`, FE hiển thị "Không phát hiện lỗi" cả khi chưa chạy). Đã bổ sung đọc lớp chữ PDF trực tiếp (`pymupdf`), tách dòng/cột bằng không gian & đồng nghĩa Anh/Việt, cảnh báo `UNCOMPARED`, lỗi `NOT_DOC`, và kiểm chứng trên 2 template mới + `samples/files`.
- [x] F5: Giao diện nền trắng tối giản, token CSS (`#4f46e5`), icon `lucide-react`, nút phân đoạn phương pháp, danh sách lỗi & hàng gọn. Tham khảo bố cục: `https://raw.githubusercontent.com/VoltAgent/awesome-design-md/main/design-md/ollama/DESIGN.md` (đã xóa khỏi `.cache/`).

### Triển khai 24/7 (D1–D6)
- [ ] D1: Hoàn thiện `deploy/Dockerfile`, `.dockerignore`, `deploy/compose.yml`, `deploy/entrypoint.sh`, migration SQLite pass (`test_deploy_protections.py`); chưa test migration PostgreSQL và `docker build` do thiếu Docker daemon.
- [ ] D2: Hoàn thiện Caddy (`deploy/caddy-entrypoint.sh`) + rate limit `/api/`, tắt `/docs`/`/openapi.json` ở `prod`, giới hạn upload chunk, `CK_MAX_JOBS`, `CK_LLM_DAILY_MAX`; đã test FastAPI local (`test_deploy_protections.py`), chưa test Caddy `basic_auth` 401 thực tế.
- [ ] D3: Hoàn thiện `scripts/cleanup.py` (đã test pass) và `deploy/backup.sh`; chưa thử khôi phục thực tế trên container PostgreSQL.
- [x] D4: Hoàn thiện `deploy/update.sh`, log ra stdout + `json-file` rotation (`10m` x `5`), hướng dẫn firewall/SSH/unattended-upgrades trong `docs/deploy.md`.
- [ ] D5: Chưa đo được RAM đỉnh/thời gian trong container cho 3 PDF (A, C, B CPU) do Docker Desktop chưa chạy.
- [ ] D6: Hoàn thiện `docs/deploy.md` (36 dòng), mục `Triển khai` trong `README.md` (4 dòng), `.env.example`, `docker compose config -q` pass; chưa chạy stack container với `CK_DOMAIN=localhost`.

## Chặn
- Git (commit/push): Workspace hiện tại giải nén không có `.git` và `git push --dry-run` với tài khoản Windows Credential Manager (`nguyenthinhuy04062006-droid`) bị từ chối `403 Permission denied` trên `khanhlinh616/EL_UTH_N10.git` — cần cấp quyền Collaborator hoặc đăng nhập đúng tài khoản có quyền ghi và cấu hình git local (`chipbong.616@gmail.com`).
- P6 (Tesseract) & FE build: Máy thực nghiệm chưa cài `tesseract.exe` và `node`/`npm` — cần cài Tesseract OCR và Node.js để chạy A+Tesseract và `npm run build`.
- P7 (API LLM thật): `.env` chưa có `CK_LLM_PROVIDER`, `CK_LLM_MODEL`, `CK_LLM_KEY` — cần người dùng chọn provider/model và cấp API key vào `.env`.

## Kết quả
Lấy từ bảng `evals` (`data/ck15.db`) trên máy RTX 3050 6GB (`seed=42`, `num_sets=60`, `noise=light`, `warmup_ms` tách riêng):

| Tập | Phương pháp (OCR) | Trạng thái | F1 | Precision | Recall | Macro-F1 | Doc Exact | Err Det (Mode b) | False Alarm | Avg (ms) | Med (ms) | P95 (ms) | Ghi chú |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `val` (21 doc) | B (`paddle`) | `done` | 0.952 | 0.952 | 0.952 | 0.936 | 61.9% | - | 14.3% | 1534.1 | 1559.6 | 2136.0 | `warmup=10520.6ms` |
| `val` (21 doc) | A (`paddle`) | `done` | 0.584 | 0.678 | 0.513 | 0.570 | 19.0% | - | 100.0% | 1547.3 | 1571.4 | 2091.2 | Chẩn đoán OCR |
| `test` (52 doc) | A (`tesseract`) | `not_run` | - | - | - | - | - | - | - | - | - | - | Thiếu `tesseract.exe` |
| `test` (52 doc) | B (`paddle`) | `done` | 0.944 | 0.946 | 0.942 | 0.916 | 61.5% | 75.0% | 14.3% | 2819.8 | 2714.4 | 4960.6 | `warmup=18913.0ms` |
| `test` (52 doc) | C (`paddle`) | `not_run` | - | - | - | - | - | - | - | - | - | - | Thiếu `CK_LLM_KEY` |
| `test` (52 doc) | A (`paddle`) | `done` | 0.614 | 0.729 | 0.531 | 0.583 | 9.6% | 75.0% | 100.0% | 2876.9 | 2755.9 | 4240.1 | Chẩn đoán OCR |
| `test_seen` (26 doc) | B (`paddle`) | `done` | 0.966 | 0.966 | 0.966 | 0.948 | 69.2% | 66.7% | 0.0% | 2121.7 | 1411.8 | 5004.3 | `tpl_0..2` |
| `test_unseen` (26 doc) | B (`paddle`) | `done` | 0.922 | 0.926 | 0.918 | 0.884 | 53.8% | 100.0% | 25.0% | 1483.9 | 1464.4 | 2000.7 | `tpl_3` chưa thấy |

- Chế độ (a) kiểm tra quy tắc trên ground truth của `test`: `4/4` lỗi phát hiện đúng (`detection_rate = 100%`, `err_f1 = 1.0`, `false_alarm_rate = 0.0%`).
- Chi tiết báo cáo xem tại `docs/report.md`.
