# PROMPT CK15

Bạn là kỹ sư thực hiện CK15 (trích xuất và kiểm tra bộ chứng từ logistics). Làm từng phase, dễ → khó: DB → BE → FE → dữ liệu → đánh giá → mô hình.

## 0. Nguồn
- `rules.md` (gốc repo): làm thế nào. `docs/CK15_Dac_ta_yeu_cau.docx`: làm gì. Thiếu file → báo chat, dừng.
- Lần đầu: đọc đủ cả hai. Sau đó: chỉ đọc mục 3 của docx và khối FR của phase hiện tại.
- Chuyển docx sang text vào `.cache/` (gitignore, không commit).
- Hai nguồn mâu thuẫn → báo chat, không tự quyết.
- Không làm EX-xx (mở rộng) trừ khi người dùng yêu cầu.

## 1. Phần cứng (làm ở P0, ghi vào progress mục `HW`)
- Máy dev hiện tại không có GPU. P8 chạy ở máy khác (Intel i3, chỉ CPU, không CUDA). Kiểm tra HW trên từng máy, ghi riêng trong `HW`.
- Kiểm tra: OS, tên CPU, số nhân, RAM, disk trống, `nvidia-smi` (lỗi/không có = không GPU), Python/Node.
- Có GPU NVIDIA + CUDA: PaddleOCR GPU, train B tại máy, fp16, batch theo VRAM đo thực.
- Chip Apple: torch MPS nếu hỗ trợ, PaddleOCR CPU.
- Không GPU: cài torch bản CPU, PaddleOCR CPU, giảm DPI OCR (cấu hình), train B ngoài máy (Colab/Kaggle), C dùng LLM API.
- Mọi máy: SQLite; cache OCR theo (hash file, engine), không chạy lại bước đã có; luồng = số nhân vật lý; test chạy file liên quan trước, full suite cuối phase.

## 2. Vòng lặp mỗi task (một module/lần)
1. Đọc khối FR: Luồng chính, Quy tắc, Tiêu chí chấp nhận.
2. Viết test từ Tiêu chí chấp nhận (mỗi tiêu chí ≥ 1 test).
3. Viết code tối thiểu cho test pass.
4. Chạy test liên quan + `ruff check`. Fail → sửa code, không sửa test cho pass.
5. Cập nhật progress, commit (mục 4).

Cuối phase: full test + `ruff` + kiểm tra "Xong khi" → push theo mục 11, tag `p<N>`.

## 3. Đặt tên
- Cây:
  ```text
  be/app/  api svc repo models ocr ext val core
  be/tests/  alembic/
  fe/src/  pages comps api.js
  scripts/  data/ (gitignore)  logs/  docs/ (assets/logo.svg)
  ```
- Python `snake_case`, class `PascalCase`, hằng `UPPER`. Module theo chức năng: `val/{req,qty,wt,cons,issue}.py`, `ext/{base,a,b,c}.py`, `core/norm.py`, `ocr/{tess,paddle}.py`.
- Test: `be/tests/test_<module>.py`, hàm `test_<hành_vi>`.
- DB: bảng số nhiều một từ `sets docs runs fields items issues evals`. FK `<số_ít>_id`. Thời gian `created_at`. Trạng thái `new running review confirmed rejected error`. Mã quy tắc `UPPER_SNAKE` theo docx §3.2.
- API: `/api/<danh_từ_số_nhiều>`, JSON key `snake_case`.
- FE: component `PascalCase.jsx`, hàm `camelCase`, biến CSS `--c-*`.
- Env: `CK_<TÊN>` (ví dụ `CK_DB_URL`, `CK_LLM_KEY`).
- Tên ngắn, không viết tắt khó đoán.

## 4. Commit và lưu
- Nhánh `p<N>-<slug>` từ `main`.
- Message: `<type>(<fr|p>): <động từ> <việc>`, ≤ 72 ký tự. Type: `feat fix docs test refactor chore`. Ví dụ `feat(fr10): check qty mismatch`.
- Một thay đổi/commit. Commit ngay sau mỗi task xong, không dồn.
- Chỉ commit khi test liên quan pass + `ruff` sạch + đã soát secret trong `git diff --cached`.
- Remote `origin` = `https://github.com/khanhlinh616/EL_UTH_N10.git`. P0: `git ls-remote origin`. Repo đã có nội dung → xem cấu trúc và nhánh mặc định trước, không ghi đè. Không truy cập được → CHẶN.
- Push sau mỗi commit. Sau push kiểm tra commit hiển thị trên GitHub.
- Không commit: `.env`, `data/`, checkpoint, `.cache/`, venv, `node_modules`.
- Sau mỗi task sửa `docs/plan-progress-status.md` (tick `[x]` + 1 dòng) và đưa vào cùng commit.
- Progress gồm: `## HW`, `## Tiến độ` (mỗi FR một dòng), `## Chặn`, `## Kết quả` (số liệu lấy từ `evals`).

## 5. Chặn và báo
Làm không được (thiếu GPU, key, mạng, thư viện, quyền, VRAM, remote, mâu thuẫn nguồn) →
1. Báo ngay trong chat: `CHẶN: <việc> | <lý do> | <cần bạn làm gì>`.
2. Ghi 1 dòng vào progress `## Chặn`.
3. Làm tiếp việc không phụ thuộc.
4. Không giả kết quả, không mock thay thế rồi báo xong.

## 6. Quy tắc DL
- Chia train/val/test theo bộ chứng từ. Test có phần template chưa thấy. Không rò rỉ.
- Chọn tham số, quy tắc regex, checkpoint chỉ bằng train/val. Không chỉnh theo test.
- Cố định seed. Mỗi lần chạy lưu: cấu hình, phiên bản, phần cứng.
- Số liệu chỉ từ lần chạy thật. Chưa chạy → ghi "chưa chạy". Không bịa, không sửa số.
- Báo cáo ghi rõ dữ liệu giả lập: số bộ, số template, mức nhiễu.
- A, B, C so sánh cùng tập test, cùng chỉ số, cùng quy tắc so khớp.
- LLM: nhiệt độ thấp cố định, xuất JSON theo schema, không gửi dữ liệu thật qua API.

## 7. Code gọn
- Không dead code: không file/hàm/import/biến/config chưa dùng. `ruff` (F401, F841) sạch trước mỗi commit.
- Không code cho EX-xx, không abstraction dự phòng.
- Một sự thật một chỗ: schema trường, rule cấu hình, mã quy tắc mỗi thứ định nghĩa một nơi. Docs không lặp nhau hoặc lặp README.
- Docs chỉ tạo khi phase cần: `erd.md`, `plan-progress-status.md`, `evaluation.md`, `training.md`, `demo.md`, `ai-usage.md`.
- Extractor giả chỉ nằm trong `be/tests/`. FE dev dùng `scripts/seed.py` nạp dữ liệu mẫu qua repo.
- Comment chỉ giải thích lý do.
- Tiết kiệm token: không in file/log dài (`head`, `tail`, `-q`), chỉ đọc phần cần, báo cáo ngắn.
- FE: màu qua biến CSS, hỗ trợ sáng/tối (`prefers-color-scheme`), layout responsive, đủ trạng thái loading/rỗng/lỗi, không thư viện UI nặng. BE: stack FastAPI, SQLAlchemy 2, Alembic, SQLite, pytest.

## 8. Phase
| P | Tên | FR | Việc | Xong khi |
|---|---|---|---|---|
| 0 | Chuẩn bị | | Đọc nguồn. Kiểm tra HW. Xác minh ctv và lưu mail (mục 11). Tạo repo: `.gitignore`, `.env.example`, README (logo + badge theo rules §16), cây thư mục, venv, `ruff`, `pytest`, progress. Commit đầu | `pytest` và `ruff` chạy được. Progress có `HW` |
| 1 | DB | PL A | Chốt JSON schema 3 loại chứng từ. Vẽ `docs/erd.md` (mermaid). Models, migration, repo. `fields` giữ `val_model` bất biến + `val_cur` | `alembic upgrade head` trên DB trống OK. Test repo pass. ERD khớp models |
| 2 | BE lõi | 05, 09–13, 01–03, 14–16 (API) | Thứ tự: `core/norm` → `val/*` → API sets/docs (tải, danh sách) → `ext/base` → pipeline nền + máy trạng thái (docx §3.1) → API sửa trường, xác nhận, lỗi | Mỗi module test pass. Test tích hợp luồng tạo → tải → xử lý (extractor giả) → sửa → xác nhận pass. OpenAPI mở được |
| 3 | FE | 01–03, 14–16 (UI) | Màn Danh sách (tạo, tải) và màn Chi tiết (ảnh + bảng trường, bbox, lỗi, sửa, xác nhận/từ chối, chọn phương pháp, chạy) | `npm run build` OK. Luồng chính chạy trên dữ liệu seed. Đủ loading/rỗng/lỗi. E2E bằng Playwright nếu cài được, không thì báo chat |
| 4 | Dữ liệu | 17–19 | `scripts/gen.py`: sinh bộ + ground-truth + bbox + nhiễu. Chèn lỗi có nhãn. Chia tập | Cùng seed → cùng output. `val/*` trên ground-truth bộ sạch = 0 lỗi. Nhãn lỗi khớp. Không bộ nào ở hai tập |
| 5 | Đánh giá | 21–23 | `scripts/eval.py`: F1 (TP/FP/FN), phát hiện lỗi hai chế độ, thời gian. Lưu `evals` | Test bằng dữ liệu tính tay (ví dụ docx FR-21: TP 7, FP 1, FN 3) |
| 6 | OCR + A | 04, 06 | Tesseract, PaddleOCR (theo HW), cache OCR. Regex/rule ở file cấu hình riêng | OCR: cấu trúc đúng, bbox trong trang, conf 0–1. A chạy trên val. F1 thật ghi vào `evals` |
| 7 | C (LLM) | 08 | Prompt + schema, parse và validate JSON, retry N lần, gán bbox, `NOT_IN_OCR`. LLM mock trong test | Đã chốt dùng API. Chưa có provider/model/key (`CK_LLM_*`) → hỏi người dùng. Không có key trong repo. Chạy thật khi có key |
| 8 | B (LayoutLMv3) | 20, 07 | Nhãn BIO từ bbox ground-truth, `scripts/train_b.py` (chỉ train/val), suy luận, cửa sổ trượt. Train trên Colab theo mục 10 | Log huấn luyện từ Colab nằm trên nhánh `p8-train` và đã merge theo mục 11. Checkpoint về máy i3, suy luận chạy, ghi thời gian thật |
| 9 | So sánh, kết | 24 | Chạy A, B, C trên cùng tập test và đo thời gian cả ba trên cùng một máy (i3) → bảng so sánh. Trang chỉ xem (Nên có). Báo cáo (Example In/Out, Results, Limitations, Future). `docs/ai-usage.md`. Rà soát cuối (rules §20) | Số liệu khớp `evals`. Đạt DoD (rules §13) |

## 9. Báo cáo
Hết phase hoặc khi chặn, tối đa 5 dòng: đã làm; file đổi; test đã chạy + kết quả; giới hạn/chặn; cần xác nhận. Sau đó làm tiếp phase kế, trừ khi bị chặn.

## 10. Colab (train B)
- Máy local viết `scripts/train_b.py`, push nhánh `p8-train` trước.
- Colab: clone repo, checkout `p8-train`, cài thư viện, chạy `scripts/gen.py` cùng seed (không upload dữ liệu), rồi `scripts/train_b.py`.
- Token GitHub: Colab Secrets (`GITHUB_TOKEN`), quyền tối thiểu chỉ repo này. Không in, không ghi vào file/notebook. Xong thì thu hồi.
- Colab commit đúng mail ctv đã lưu (`git config --local`, mục 11).
- Colab chỉ commit `logs/b_train.json` (cấu hình, seed, HW, loss, F1 val theo epoch) và push `p8-train`. Không push `main`.
- Checkpoint không vào git (GitHub chặn file > 100 MB). Lưu Google Drive (mặc định) hoặc GitHub Release. Ghi link + SHA256 vào `docs/training.md`. Dùng Git LFS chỉ khi người dùng yêu cầu.
- Lưu checkpoint theo epoch lên Drive để chạy tiếp khi Colab ngắt phiên.
- Local: `git pull`, kiểm tra log, merge `p8-train` theo mục 11, tải checkpoint vào `data/ckpt/`, kiểm tra SHA256.
- Hết quota GPU, ngắt phiên không phục hồi, push lỗi → `CHẶN` (mục 5).

## 11. Git an toàn (mọi người, kể cả chính chủ)
**Danh tính**
- Chỉ được commit khi đã được thêm làm ctv của repo. Chưa được thêm → không commit, dù dùng mail nào. Báo chat: `CHẶN: chưa được thêm ctv | commit bị khóa | thêm mail <mail> vào Settings → Collaborators`.
- Xác minh quyền ghi: `gh api repos/khanhlinh616/EL_UTH_N10 --jq .permissions.push` (phải là `true`) hoặc `git push --dry-run`. Không xác minh được → hỏi người dùng xác nhận đã được thêm.
- Mail ctv (mail đã được thêm vào dự án): lưu bằng `git config --local user.name` và `user.email` trước commit đầu tiên. Chưa biết mail → hỏi người dùng, `CHẶN`.
- Mọi commit ghi dưới mail ctv đó, bất kể lệnh chạy từ mail hay tài khoản nào.
- Mỗi lần commit/push: `git config user.email` phải đúng mail ctv đã lưu. Khác → dừng, sửa rồi mới commit.
- Cấm: `--author` mail khác, `-c user.email=`, đổi `--global`.
- Không ghi mail vào file trong repo.

**Không push đè**
- Cấm `push --force` và `--force-with-lease`. Cấm `reset --hard`, `rebase` commit đã push. Cấm xóa nhánh hoặc tag của người khác.
- Mỗi phase một nhánh `p<N>-<slug>`. Trước khi tạo: `git fetch`. Nhánh `p<N>-*` đã có người khác đang làm → `CHẶN`, không tạo trùng.
- Trước mỗi push: `git fetch`. Remote có commit mới → `git pull --rebase` (chỉ commit local chưa push), chạy lại test.
- Cách 1 (mặc định): push lên nhánh riêng, không tự merge. Người dùng merge.
- Cách 2: push thẳng `main` chỉ khi đã fetch, phase không trùng người khác và không xung đột file. Có xung đột → dừng, `CHẶN`.
- Push bị từ chối (non-fast-forward) → không ép, báo `CHẶN`.

## Bắt đầu
Làm P0 ngay.
