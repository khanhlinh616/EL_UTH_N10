# Triển khai CargoLens (VPS + Domain + HTTPS)

## 1. Chuẩn bị VPS, domain & bảo mật server
1. Thuê VPS Ubuntu LTS, mua domain và trỏ bản ghi **A** về IP public của VPS.
2. Cài Docker + Compose plugin; chỉ đăng nhập SSH bằng khóa (`PasswordAuthentication no` trong `/etc/ssh/sshd_config`).
3. Bật firewall UFW (`ufw allow 22,80,443/tcp && ufw enable`) và tự động cập nhật bảo mật (`dpkg-reconfigure -plow unattended-upgrades`).

## 2. Cấu hình `.env` trên server
```bash
cp .env.example .env
docker run --rm caddy:2-alpine caddy hash-password --plaintext 'MAT_KHAU_MANH'
```
- Điền `CK_ENV=prod`, `CK_DOMAIN=domain-cua-ban.com`, `POSTGRES_PASSWORD`, `CK_LLM_KEY`.
- Điền `CK_BASIC_AUTH_USER` và `CK_BASIC_AUTH_HASH` để bật Basic Auth; để trống 2 biến này nếu muốn tắt Basic Auth.

## 3. Chạy lần đầu & cập nhật
- Khởi chạy: `docker compose -f deploy/compose.yml up -d --build` (app tự chạy `alembic upgrade head` trước khi mở cổng 8000).
- Kiểm tra `/healthz` trả `{"status":"ok"}`. Cập nhật bản mới (giữ nguyên dữ liệu): `bash deploy/update.sh`.

## 4. Backup, khôi phục & dọn dữ liệu cũ
- Backup thủ công/cron: `bash deploy/backup.sh` (chạy `pg_dump` + nén `uploads`, giữ `CK_BACKUP_KEEP` bản).
- Khôi phục DB & file từ bản backup:
```bash
gunzip -c backups/db_YYYYmmdd_HHMMSS.sql.gz | docker compose -f deploy/compose.yml exec -T db psql -U ck15 -d ck15
docker compose -f deploy/compose.yml exec -T app sh -c "rm -rf /app/data/uploads/* && tar -xzf - -C /app/data" < backups/uploads_YYYYmmdd_HHMMSS.tar.gz
```
- Dọn hồ sơ quá hạn `CK_RETENTION_DAYS` (cron hằng ngày trên host): `0 3 * * * cd /path/to/repo && .venv/bin/python scripts/cleanup.py`.

## 5. Tài nguyên đo được (D5) & cấu hình tối thiểu
- **Trạng thái đo container:** Chưa đo được (CHẶN: Docker Desktop chưa chạy trên máy kiểm thử nên chưa build/run container để đo RAM đỉnh và khôi phục thực tế trên PostgreSQL).
- Khi chạy được Docker, đo 1 bộ 3 PDF bằng A, C, B (CPU) trong container (`docker stats --no-stream`) rồi điền RAM đỉnh và cấu hình VPS tối thiểu tại đây.

## 6. Sự cố thường gặp
- `401 Unauthorized`: sai `CK_BASIC_AUTH_USER`/`CK_BASIC_AUTH_HASH`; xem log Caddy: `docker compose -f deploy/compose.yml logs -f caddy`.
- `413` / `429`: vượt `CK_MAX_UPLOAD_MB` hoặc `CK_RATE_LIMIT_PER_MIN` / `CK_LLM_DAILY_MAX`.
- App không lên hoặc lỗi DB: `docker compose -f deploy/compose.yml logs -f app db`.
