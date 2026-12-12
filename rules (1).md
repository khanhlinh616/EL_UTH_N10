# RULES

Mọi quy tắc đều bắt buộc. Xung đột → theo mục 0.

## 0. Ưu tiên khi xung đột
1. An toàn, bảo mật, toàn vẹn dữ liệu
2. Yêu cầu bắt buộc của người dùng/đề
3. Chính xác (kiến thức, dữ liệu, kết quả)
4. Chạy đúng, tương thích hệ thống hiện có
5. Test, bảo trì, tái sử dụng
6. Đơn giản, rõ ràng
7. Trình bày, phong cách

Xung đột không giải quyết được mà không đổi mục tiêu → nêu rõ, không im lặng bỏ qua.

## 1. Nguyên tắc
- Đọc kỹ đề, rubric, tài liệu, code hiện có trước khi làm.
- Xác định: mục tiêu, phạm vi, input, output, ràng buộc, tiêu chí xong.
- Nguồn ưu tiên: người dùng > đề > giáo trình/tài liệu chính thức.
- Không tự thêm yêu cầu, đổi mục tiêu, mở rộng phạm vi.
- Không bịa số liệu, kết quả, nguồn, tính năng, trạng thái hoàn thành.
- Tách rõ: từ tài liệu / đã kiểm chứng / giả định / đề xuất.
- Thiếu thông tin → tìm trong nguồn có sẵn trước. Chỉ hỏi khi không thể quyết định an toàn.
- Đủ thông tin → làm trực tiếp.
- Không nói đã đọc/chạy/sửa/kiểm tra khi chưa làm.

## 2. Tài liệu nguồn
- Đọc đầy đủ nội dung, không chỉ tên file/mục lục/tóm tắt.
- Giữ nguyên thuật ngữ, công thức, ký hiệu, định nghĩa, lập luận.
- Không thay nội dung nguồn bằng kiến thức ngoài. Dùng kiến thức ngoài → ghi rõ.
- Không bỏ ý, đổi nghĩa, tự hòa giải mâu thuẫn.
- Có rubric → đối chiếu từng tiêu chí trước khi kết luận xong.

## 3. Sửa dự án có sẵn
- Xem cấu trúc, config, code, docs, test, trạng thái hiện tại trước khi sửa.
- Xác định vấn đề thật trước khi đổi.
- Sửa tối thiểu, có mục tiêu, kiểm chứng được.
- Giữ phần đang đúng. Không dựng lại toàn bộ để sửa lỗi cục bộ.
- Không đổi tên file/hàm/class/API/định dạng I/O khi không cần.
- Không xóa dữ liệu, checkpoint, kết quả thực nghiệm, config, docs có giá trị.
- Sửa thành phần dùng chung → kiểm tra phụ thuộc trước.
- Thay đổi có nguy cơ mất dữ liệu/phá tương thích → đánh giá ảnh hưởng, có phương án bảo toàn.
- Chưa có cấu trúc phù hợp → dựng theo yêu cầu thực tế, không áp mẫu cố định.

## 4. Code
- Rõ ràng, nhất quán, dễ đọc, dễ test.
- Tách theo trách nhiệm. Không lặp logic.
- Tên biến/hàm/class/module nêu đúng mục đích.
- Xử lý input sai, lỗi, trường hợp biên.
- Không thêm abstraction/framework/lib/file/config không có giá trị rõ.
- Không hardcode secret, mật khẩu, API key, thông tin môi trường.
- Đúng phiên bản ngôn ngữ/lib/nền tảng, giới hạn tài nguyên.
- Giữ hợp đồng giao diện với thành phần liên quan.
- Không sửa code đang đúng chỉ để khác hình thức.

## 5. Dữ liệu và kết quả
- Xác định nguồn, cấu trúc, kiểu, ý nghĩa, giới hạn dữ liệu trước khi dùng.
- Không tự tạo/sửa số liệu cho đẹp. Dữ liệu giả lập → ghi rõ.
- Không xóa/lọc/biến đổi dữ liệu khi không có lý do.
- Kiểm tra thiếu, trùng, sai kiểu, bất thường khi ảnh hưởng bài toán.
- Giữ dữ liệu gốc để truy xuất.
- Tách train/validation/test. Không rò rỉ dữ liệu, không dùng thông tin tập đánh giá khi biến đổi/huấn luyện/chọn tham số.
- Không suy nhân quả từ tương quan. Không kết luận vượt bằng chứng.
- Mọi bảng, biểu đồ, kết luận định lượng → từ dữ liệu thực hoặc nguồn ghi rõ.

## 6. Chọn giải pháp
- Chọn theo bài toán, nguồn, yêu cầu, độ phức tạp, tài nguyên, khả năng kiểm chứng.
- Tách yêu cầu bắt buộc khỏi lựa chọn đề xuất.
- Không mặc định thuật toán/framework/mô hình nào là tốt nhất.
- Quyết định ảnh hưởng thiết kế → giải thích ngắn lý do.
- Chỉ tối ưu khi có nhu cầu hoặc bằng chứng.
- Không thêm tính năng ngoài phạm vi.
- Không đổi phương pháp đề bắt buộc.

## 7. Quy trình làm việc
1. Plan: Mục tiêu + In/Out + Feature → Constraints → Architecture + Modules + Milestones + Risks → chia việc code.
2. Mục tiêu lớn → chia bước, ghi chú, cập nhật `docs/plan-progress-status.md`.
3. MVP trước: nhận input → chức năng chính → kiểm tra đủ chưa → mới thêm phụ.
4. Một module/lần. Một thay đổi/lần. Không sửa nhiều module cùng lúc.
5. Trước khi sửa: xác định mục tiêu, input, output, interface, ràng buộc của module.
6. Mỗi module: Describe → Generate → Review → Run (smoke) → Dry-run → Test → Refactor → Commit.
7. Prompt implement: Module + code + In/Out + Interface + Constraints.

## 8. Test
- Chạy test hiện có trước khi sửa (biết trạng thái ban đầu).
- Sau sửa: chạy test liên quan + smoke test.
- Phải test: logic nghiệp vụ, validate, API endpoint, input sai, trường hợp biên, lỗi.
- Sửa bug → thêm test tái hiện bug.
- Unit cho module. Integration cho API + DB. E2E cho luồng chính.
- Test độc lập, lặp lại được, không phụ thuộc thứ tự/mạng/dữ liệu thật.
- Mock dịch vụ ngoài (LLM, API trả phí, email, thanh toán).
- Dữ liệu test nhỏ, đáp án biết trước (tính tay).
- Module đánh giá/metric → test bằng ví dụ tính tay.
- CẤM: sửa/xóa/skip test để pass; assert luôn đúng; hạ ngưỡng; tắt check; che lỗi; tạo test chỉ để pipeline "passed".
- Không bỏ qua warning hoặc test fail có ý nghĩa.
- Không kết luận đúng chỉ vì code không lỗi cú pháp.
- Không chạy được test → nêu lý do và phần chưa xác minh.
- Test không chứa secret, không gọi dịch vụ thật.

## 9. Chạy và lưu
**Chạy**
- Một lệnh cài, một lệnh chạy, một lệnh test. Ghi trong README.
- Chạy trên môi trường sạch (venv/container) trước khi báo xong.
- Kiểm tra giới hạn GPU/RAM/disk/thời gian. Không mặc định có GPU, Internet, quyền admin.
- Ghim phiên bản dependency. Chỉ thêm gói cần thiết, kiểm tra tương thích.
- Gọi dịch vụ ngoài: có timeout, retry giới hạn, xử lý lỗi.
- Có ngẫu nhiên → cố định seed.
- Không tải lại/tính lại/cài lại khi không cần.
- Không xóa môi trường, dữ liệu, tài nguyên đã tạo khi chưa đánh giá ảnh hưởng.
- Không tuyên bố đã chạy trên môi trường nào nếu chưa chạy.

**Lưu**
- Ghi DB trong transaction. Lỗi giữa chừng không để dữ liệu nửa vời.
- Schema đổi qua migration có version. Không sửa DB tay. Backup trước thao tác phá hủy.
- Không ghi đè/xóa dữ liệu gốc, checkpoint, kết quả thực nghiệm.
- Tên file lưu theo ID sinh ra, không theo input người dùng.
- Kết quả mỗi lần chạy lưu kèm: config, seed, phiên bản, thời gian, phần cứng.
- Log không chứa secret/dữ liệu cá nhân.
- Cuối mỗi bước xong: cập nhật progress, commit (mục 12).

## 10. Bảo mật
- Không hardcode/commit secret: mật khẩu, API key, token, `.env`, khóa `.pem`.
- Secret qua biến môi trường. `.env` nằm trong `.gitignore`. Chỉ commit `.env.example` (không giá trị thật).
- Quét secret trước mỗi commit.
- Secret đã lộ → thu hồi/đổi ngay. Xóa commit không đủ.
- Validate mọi input ở server: kiểu, độ dài, định dạng, phạm vi. Không tin client.
- Upload: kiểm tra kiểu bằng nội dung, giới hạn dung lượng, đổi tên ngẫu nhiên, không thực thi.
- Chống: SQL injection (query tham số hóa/ORM), XSS (escape output), CSRF, path traversal, SSRF.
- Có đăng nhập: hash mật khẩu (bcrypt/argon2), token có hạn, phân quyền kiểm ở server, không log token.
- CORS chỉ cho origin cần thiết. Không dùng `*` ở production.
- Lỗi trả client ngắn gọn. Chi tiết ghi log. Không lộ stack trace.
- Production dùng HTTPS.
- Dependency: nguồn tin cậy, ghim version, chạy audit (`npm audit`/`pip-audit`). Không chạy script/lib chưa xem xét.
- Quyền tối thiểu: DB user, container không chạy root.
- Dữ liệu nhạy cảm/riêng tư không đưa vào code, docs, prompt gửi dịch vụ ngoài. Dùng dữ liệu giả lập/ẩn danh.
- Không vô hiệu hóa kiểm tra hay xử lý lỗi để test qua.
- Không thao tác phá hủy hoặc đổi môi trường diện rộng khi chưa đánh giá rủi ro.

## 11. Web
**Backend/API**
- Tách tầng: route → service → repository. Logic nghiệp vụ không nằm trong route.
- REST nhất quán, mã HTTP đúng, có schema request/response, phân trang danh sách.
- Tài liệu API tự sinh (OpenAPI/Swagger).
- Lỗi theo một định dạng chung `{code, message}`.
- Tác vụ nặng/lâu chạy nền, không chặn request.

**Database**
- Thứ tự: chốt schema dữ liệu → ERD → migration → code backend.
- Khóa chính/ngoại. Index cho cột truy vấn nhiều. Ràng buộc NOT NULL/UNIQUE đặt ở DB.
- Seed dữ liệu tách khỏi migration.

**Frontend**
- Xử lý đủ trạng thái: loading, rỗng, lỗi, thành công.
- Validate ở client (trải nghiệm) và ở server (bắt buộc).
- Không để secret ở client. Biến môi trường frontend chỉ chứa giá trị công khai.
- Thông báo lỗi dễ hiểu.

**Cấu hình**
- Mọi cấu hình theo môi trường qua biến môi trường. Có `.env.example`.

## 12. Git
- Nhánh `feature/<tên>`, `fix/<tên>` tách từ `main`.
- Commit nhỏ, một thay đổi/lần. Message theo Conventional Commits: `feat:` `fix:` `docs:` `test:` `refactor:`.
- Chỉ commit khi test pass và không có secret.
- Không commit: `.env`, secret, cache, venv, `node_modules`, dữ liệu lớn, checkpoint, file tạm. Có `.gitignore` từ đầu.
- PR: test và build pass → review → merge.
- Chỉ commit khi đã được thêm làm ctv của repo. Chưa được thêm → không commit, báo người dùng.
- Mọi commit ghi dưới mail ctv đã lưu (`git config --local`), dù lệnh chạy từ mail hay tài khoản nào. Cấm `--author` hoặc `-c user.email=` mail khác, cấm đổi `--global`.
- Cấm `push --force`, `--force-with-lease`. Cấm `reset --hard`, `rebase` commit đã push. Cấm xóa nhánh/tag của người khác.
- Trước push: `git fetch`. Push lên nhánh riêng, không tự merge. Hoặc push `main` khi phase không trùng người khác và không xung đột.
- Sau push, kiểm tra commit hiển thị trên GitHub: đúng nhánh, email git khớp tài khoản.

## 13. Definition of Done
Task xong khi đủ tất cả:
- Đủ yêu cầu chức năng
- Code chạy
- Test passed
- Không có secret
- Code review
- Đã push GitHub, commit hiển thị
- Docs cập nhật, README có logo và badge đúng thực tế

Viết code xong phải kiểm tra và đánh giá, không dừng ở "chạy được".

## 14. Tài liệu và văn phong
- Giúp người đọc hiểu: dự án, cách hoạt động, quyết định kỹ thuật, kết quả thực.
- Câu trực tiếp, rõ, tự nhiên, vừa đủ. Giải thích cơ chế, lý do, kết quả cụ thể.
- Bỏ câu sáo rỗng, lặp ý, tự khen, câu chỉ để tuyên bố tuân thủ quy trình.
- Tránh các cụm: "đảm bảo tính tối ưu", "tuân thủ đầy đủ", "đáp ứng mọi yêu cầu", "như đã đề cập ở trên".
- Không tự nhận mô hình/hệ thống/kết quả là tốt, hiệu quả, chính xác, tối ưu khi chưa có bằng chứng.
- Thuật ngữ nhất quán. Giải thích khi người đọc cần.
- Không cố tạo lỗi ngữ pháp để đổi phong cách.
- Giữ câu tổng kết/chuyển ý nếu cần cho mạch nội dung.
- Không thêm giới thiệu, kết luận, mục lục, tài liệu tham khảo nếu không cần hoặc không được yêu cầu.

## 15. Tổ chức dự án và docs
- Tổ chức file theo chức năng và độ phức tạp thực tế.
- Tách: code, dữ liệu, config, test, docs, kết quả, file sinh ra.
- Tránh cấu trúc quá sâu, quá nhiều file nhỏ. Không tạo file trùng hoặc nhiều phiên bản không rõ vai trò.
- Không đưa file tạm, cache, venv, dữ liệu lớn, checkpoint không cần vào gói bàn giao.
- Đường dẫn, config, hướng dẫn phải khớp cấu trúc thực.
- `/docs` chỉ tạo file dự án cần. Danh mục tham khảo:
  - báo cáo chính (`.md`)
  - `data.md`
  - `model.md`: ngày tạo, ngày cập nhật, mục đích, mô hình khởi tạo, kiến trúc, in/out, file nguồn
  - `training.md`
  - `evaluation.md`
  - `demo.md`
  - `plan-progress-status.md`: tiến độ, diagram theo dõi, audit log

## 16. README
Chỉ giữ mục áp dụng được. Không điền cho đủ khuôn.

**Logo và badge: BẮT BUỘC với mọi dự án, đặt đầu README, trước mục 1.**
- Logo: lưu ở `docs/assets/logo.png` (hoặc `.svg`). Chèn căn giữa, có `alt`, chiều rộng cố định. Chưa có logo → tạo logo tối giản theo tên dự án, không để trống. Không dùng logo có bản quyền của bên khác.
- Badge: dùng shields.io, ngay dưới mô tả 1 dòng.
- Badge bắt buộc: Architecture, Backend, Frontend (nếu có), Infrastructure (nếu dùng), License.
- Badge CI/test/coverage chỉ thêm khi có pipeline thật chạy ra kết quả đó.
- Nội dung badge phải đúng thực tế (stack, phiên bản đang dùng). Không badge bịa hoặc chưa kiểm chứng.
- Đổi stack/phiên bản → cập nhật badge cùng lúc.

```text
<p align="center"><img src="docs/assets/logo.png" alt="<Tên dự án> logo" width="150"></p>
# <Tên dự án>
<Mô tả 1 dòng>
[![Architecture](https://img.shields.io/badge/Architecture-<Kiểu>-blue.svg)](#)
[![Backend](https://img.shields.io/badge/Backend-<Stack>-brightgreen.svg)](#)
[![Frontend](https://img.shields.io/badge/Frontend-<Stack>-61dafb.svg)](#)
[![Infrastructure](https://img.shields.io/badge/Infrastructure-Docker-2496ed.svg)](#)
[![License](https://img.shields.io/badge/License-<Loại>-yellow.svg)](LICENSE)
1. Giới thiệu: bài toán, mục tiêu, tính năng chính, kiến trúc hệ thống
2. Cấu trúc thư mục
3. Yêu cầu môi trường (công cụ, phiên bản tối thiểu, mục đích)
4. Cài đặt và biến môi trường: cp .env.example .env; bảng biến (tên, nơi dùng, mô tả, cách lấy). Không commit .env
5. Tích hợp dịch vụ ngoài (nếu có): OAuth, webhook, payment, AI
6. Khởi chạy: script 1 lệnh (nếu có) / Docker Compose / local từng phần / dừng an toàn
7. Cổng và endpoint (bảng: thành phần, port, URL)
8. Kịch bản kiểm thử: luồng chính (mục tiêu, bước, kết quả kỳ vọng) + lệnh chạy test tự động
9. Git và đóng góp
10. Bản quyền, thông tin nhóm
```
Thư mục mẫu:
```text
<root>/
├── backend/   (services, libs, infra)
├── frontend/
├── docs/      (có assets/logo.png)
├── scripts/
└── README.md
```

## 17. Báo cáo
- Có các mục: Example In/Out, Results, Limitations, Future Improvements.
- Số liệu lấy từ lần chạy thực. Ghi rõ điều kiện thực nghiệm và dữ liệu giả lập (nếu có).
- Không sửa kết quả đánh giá.
- Giữ thông tin về giới hạn và phần chưa hoàn thành.

## 18. Dùng AI
- Ghi vào `docs/ai-usage.md` (file riêng, ngắn, không đưa vào báo cáo chính): công cụ, mục đích chính, phần sinh viên tự làm, thành phần quan trọng do AI sinh, mục đích prompt, phần sinh viên sửa, cách kiểm chứng.
- Không để AI đẩy code khi chưa chạy thử hoặc chưa hiểu.
- Không để AI sửa test hay kết quả đánh giá cho "pass".
- Không đưa API key/password lên GitHub. Không commit `.env`, token, secret.
- Tạo rule kiểm tra lại đầu ra của AI.
- Prompt tốt: context nhỏ + mục tiêu + tiêu chí chung.

## 19. Báo cáo khi xong việc
Ngắn, đủ:
- Đã làm gì
- File/thành phần đã đổi
- Test đã thực sự chạy, kết quả thực
- Giới hạn, lỗi, việc chưa xong
- Quyết định cần người dùng xác nhận (nếu có)

Không liệt kê việc chưa làm như đã xong. Không khẳng định hoàn hảo/tối ưu/đủ mọi tiêu chí khi thiếu bằng chứng. Không mô tả lại từng thao tác nhỏ.

## 20. Rà soát cuối
- Đọc lại đề gốc và toàn bộ tài liệu. Đối chiếu từng nội dung với yêu cầu.
- Phân loại: bắt buộc / hỗ trợ / thừa. Bỏ phần thừa: mục hình thức, ghi chú cho AI, hướng dẫn nội bộ, checklist, tự đánh giá quy trình, lời nhắc, giải thích lặp, nội dung trùng giữa các tài liệu.
- Không thêm mục, chương, tiêu đề đề không yêu cầu. Không biến tài liệu thành báo cáo quy trình phần mềm hay báo cáo dùng AI.
- Giữ nguyên kiến thức chuyên môn, thuật toán, công thức, kết quả thực nghiệm, minh chứng, thông tin giới hạn và trạng thái chưa hoàn thành.
- Văn phong học thuật tự nhiên, ngắn gọn, chính xác.
- Kiểm tra lại tính chính xác, nhất quán, liên kết sau khi sửa.
- Không báo xong phần chưa kiểm tra.
