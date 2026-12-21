<p align="center"><img src="docs/assets/logo.svg" alt="CargoLens logo" width="150"></p>

# CargoLens — Hệ thống trích xuất trường và kiểm tra chéo bộ chứng từ logistics số

Hóa đơn, packing list, vận đơn.

[![Architecture](https://img.shields.io/badge/Architecture-Modular%20Monolith-blue.svg)](#)
[![Backend](https://img.shields.io/badge/Backend-Python%203.12%20%7C%20FastAPI-brightgreen.svg)](#)
[![Frontend](https://img.shields.io/badge/Frontend-React%20%7C%20Vite-61dafb.svg)](#)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](#)

## 1. Giới thiệu

CargoLens tự động hóa việc trích xuất trường theo schema từ bộ chứng từ logistics giả lập/ẩn danh, áp dụng quy tắc kiểm tra bắt buộc và đối chiếu số lượng, trọng lượng giữa các chứng từ, đồng thời hỗ trợ người dùng xem, sửa và xác nhận kết quả trên giao diện web.

Giao diện web gồm 3 mục: **Bộ chứng từ** (tạo bộ, tải file, xem ảnh/PDF và sửa/xác nhận trường), **Quy tắc & Lỗi** (trường bắt buộc, đối chiếu chéo, giải thích mã lỗi) và **Biểu đồ đánh giá** (F1, tỷ lệ phát hiện lỗi, thời gian xử lý từ `evals`).

Ba phương pháp trích xuất được triển khai và so sánh trên cùng tập dữ liệu và chỉ số (F1 trích xuất, tỷ lệ phát hiện lỗi, thời gian xử lý):
- **A**: PyMuPDF (PDF lớp chữ) / Tesseract (ảnh, scan) + regex, quan hệ không gian và tiêu đề cột (baseline).
- **B**: PyMuPDF / PaddleOCR + LayoutLMv3 fine-tune.
- **C**: PyMuPDF / PaddleOCR + LLM API xuất JSON theo schema.

## 2. Cấu trúc thư mục

```text
EL_N10/
├── be/
│   ├── app/        # api, svc, repo, models, ocr, ext, val, core
│   ├── tests/      # unit & integration tests (pytest)
│   └── alembic/    # database migrations
├── fe/
│   └── src/        # pages, comps, api.js
├── scripts/        # sinh dữ liệu, huấn luyện, đánh giá
├── docs/           # tài liệu dự án và assets/logo.svg
├── data/           # dữ liệu cục bộ (gitignore)
├── logs/           # log huấn luyện / thực thi
├── .env.example
└── README.md
```

## 3. Yêu cầu môi trường

- Python 3.12+ (khuyến nghị dùng Python 3.12 nếu cài PaddleOCR)
- Node.js 26+ / npm 11+
- PyMuPDF (đọc PDF lớp chữ trực tiếp), Tesseract OCR / PaddleOCR (cho ảnh và PDF scan)

## 4. Cài đặt và biến môi trường

```bash
cp .env.example .env
```

| Biến | Nơi dùng | Mô tả |
|---|---|---|
| `CK_DB_URL` | Backend | Chuỗi kết nối SQLite (`sqlite:///./data/ck15.db`) |
| `CK_DATA_DIR` | Backend / Scripts | Thư mục lưu tệp tải lên và dữ liệu sinh |
| `CK_MAX_FILE_MB` | Backend | Giới hạn dung lượng tệp tải lên (MB) |
| `CK_MAX_PAGES` | Backend | Giới hạn số trang PDF |
| `CK_OCR_DPI` | OCR | Độ phân giải render PDF sang ảnh |
| `CK_TESSERACT_CMD` | OCR | Đường dẫn lệnh `tesseract` |
| `CK_PADDLE_USE_GPU` | OCR | Bật/tắt GPU cho PaddleOCR |
| `CK_MODEL_B_DIR` | Extractor B | Thư mục checkpoint LayoutLMv3 |
| `CK_LLM_PROVIDER` | Extractor C | Nhà cung cấp LLM API (`gemini`, `openai`, `openai_compat`) |
| `CK_LLM_MODEL` | Extractor C | Tên mô hình LLM (mặc định `gemini-3.5-flash` khi dùng Gemini) |
| `CK_LLM_KEY` | Extractor C | Khóa API LLM (lấy từ nhà cung cấp, chỉ lưu trong `.env`, không commit) |
| `CK_LLM_TEMPERATURE` | Extractor C | Nhiệt độ cho OpenAI (`0.0`); Gemini 3 giữ mặc định của mô hình |
| `CK_LLM_MAX_RETRIES` | Extractor C | Số lần thử lại khi JSON lỗi (mặc định `2`) |
| `CK_LLM_TIMEOUT_SEC` | Extractor C | Timeout gọi API (giây) |

> Để bật **Phương pháp C** với Google Gemini: sao chép `.env.example` thành `.env`, giữ `CK_LLM_PROVIDER=gemini`, `CK_LLM_MODEL=gemini-3.5-flash`, điền `CK_LLM_KEY` rồi khởi động lại backend.

## 5. Khởi chạy và kiểm thử

```powershell
# Cài đặt môi trường Python (Windows)
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r be/requirements.txt

# Kiểm tra lint và test
.\.venv312\Scripts\ruff.exe check .
.\.venv312\Scripts\pytest.exe -q

# Khởi chạy Backend (port 8000) & Frontend (port 5173)
.\.venv312\Scripts\uvicorn.exe app.main:app --app-dir be --host 127.0.0.1 --port 8000 --reload
cd fe; npm.cmd install; npm.cmd run dev
```

## 6. Cổng và endpoint

| Thành phần | Port | URL | Ghi chú |
|---|---:|---|---|
| Frontend (React + Vite) | `5173` | `http://localhost:5173` | Giao diện web; proxy `/api` sang port `8000` |
| Backend (FastAPI) | `8000` | `http://127.0.0.1:8000` | API `/api/*` |
| OpenAPI / Swagger | `8000` | `http://127.0.0.1:8000/docs` | Tài liệu API tự sinh |

## 7. Git và đóng góp

- Nhánh làm việc theo phase: `p<N>-<slug>` tách từ `main`.
- Commit theo Conventional Commits: `<type>(<fr|p>): <động từ> <việc>`.

## 8. Triển khai

- Đóng gói chạy 24/7 qua HTTPS với `deploy/compose.yml` (`app`, PostgreSQL `db`, `caddy`).
- Xem hướng dẫn cấu hình `.env`, bảo mật VPS, backup/khôi phục và cập nhật tại [docs/deploy.md](docs/deploy.md).

## 9. Tài khoản và đăng nhập

- Cấu hình `CK_JWT_SECRET` (tối thiểu 32 ký tự) trong `.env`, chạy `alembic upgrade head`, rồi tạo tài khoản (không hỗ trợ tự đăng ký công khai):
```powershell
.\.venv\Scripts\python.exe scripts\create_user.py --username operator
```
- Script sẽ yêu cầu nhập mật khẩu 2 lần (8–64 ký tự) qua `getpass`. Mở giao diện web để đăng nhập bằng tài khoản vừa tạo (`POST /api/auth/login`, kiểm tra phiên qua `GET /api/auth/me`).
- Tài khoản có `role=admin` (tạo bằng `--role admin`) có thể xem danh sách hoặc tạo thêm user qua `GET /api/auth/users` và `POST /api/auth/users`.
- Đổi mật khẩu tài khoản hiện có: dùng nút **Đổi mật khẩu** trên web (`POST /api/auth/change-password`) hoặc chạy `.\.venv\Scripts\python.exe scripts\create_user.py --username <ten> --reset-password`.
