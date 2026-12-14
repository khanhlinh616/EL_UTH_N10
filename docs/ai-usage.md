# Ghi nhận sử dụng AI (CargoLens)

- **Công cụ**: Antigravity AI coding assistant.
- **Mục đích chính**: Hỗ trợ sinh mã nguồn khung (DB, API, validator, frontend, script sinh dữ liệu/đánh giá/huấn luyện) và viết unit test theo đặc tả `CK15_Dac_ta_yeu_cau.docx`.
- **Phần sinh viên thực hiện**: Cung cấp đặc tả yêu cầu, quy tắc dự án, xác minh quyền cộng tác viên GitHub, cung cấp môi trường/API key/Colab GPU khi chạy thực nghiệm.
- **Thành phần quan trọng do AI sinh**:
  - `be/app/models/db.py`, `be/app/core/schema.py`, `be/app/core/norm.py`
  - `be/app/val/{req,qty,wt,cons,issue}.py`
  - `be/app/svc/{sets,pipeline,review}.py`, `be/app/api/{sets,info}.py`
  - `fe/src/pages/{ListPage,DetailPage,RulesPage,MetricsPage}.jsx`
  - `scripts/{gen,eval,train_b,compare}.py`
- **Mục đích prompt**: Triển khai từng phase P0–P9 và sửa lỗi F1–F5 đúng hợp đồng schema, kiểm thử tự động, không ghi đè dữ liệu/commit.
- **Kiểm chứng**: Chạy `ruff check .`, `pytest -q` (`43 passed`), `alembic upgrade head` trên DB trống, `npm.cmd run build` cho frontend; huấn luyện thực tế `LayoutLMv3` trên RTX 3050 6GB (`logs/b_train.json`) và chạy `scripts/compare.py` lưu kết quả vào `evals`. Các phần chưa chạy thật do thiếu binary/key ngoài (`tesseract.exe`, `CK_LLM_*`) được ghi rõ là `not_run`.
