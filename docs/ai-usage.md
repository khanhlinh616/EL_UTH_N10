# Ghi nhận sử dụng AI (CargoLens)

- **Công cụ**: Antigravity AI coding assistant.
- **Mục đích chính**: Hỗ trợ sinh mã nguồn khung (DB, API, validator, frontend, script sinh dữ liệu/đánh giá/huấn luyện) và viết unit test theo đặc tả `CK15_Dac_ta_yeu_cau.docx`.
- **Phần sinh viên thực hiện**: Cung cấp đặc tả yêu cầu, quy tắc dự án, xác minh quyền cộng tác viên GitHub, cung cấp môi trường/API key/Colab GPU khi chạy thực nghiệm.
- **Thành phần quan trọng do AI sinh**:
  - `be/app/models/db.py`, `be/app/core/schema.py`, `be/app/core/norm.py`
  - `be/app/val/{req,qty,wt,cons,issue}.py`
  - `be/app/svc/{sets,pipeline,review}.py`, `be/app/api/{sets,evals}.py`
  - `fe/src/pages/{ListPage,DetailPage,EvalPage}.jsx`
  - `scripts/{gen,eval,train_b,compare}.py`
- **Mục đích prompt**: Triển khai từng phase P0–P9 đúng hợp đồng schema, kiểm thử tự động, không ghi đè dữ liệu/commit.
- **Kiểm chứng**: Chạy `ruff check .`, `pytest -q` (toàn bộ test đơn vị và tích hợp pass), `alembic upgrade head` trên DB trống, `npm run build` cho frontend. Các bước phụ thuộc phần cứng/key ngoài (`tesseract.exe`, `paddlepaddle`, `CK_LLM_*`, Colab GPU) được đánh dấu `CHẶN` để tránh bịa số liệu.
