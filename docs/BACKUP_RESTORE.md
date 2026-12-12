# Sao lưu và khôi phục OCR Workspace (v0.6.8)

Kho Git này chứa toàn bộ source, script, test, tài liệu và **dữ liệu đã mã hóa**
trong `backup/v0.6.8/`. Dữ liệu nhân sự (ảnh gốc, database, nhãn ground truth,
bằng chứng QA) chỉ có ở dạng archive mã hóa. Khóa giải mã **không** nằm trong Git.

## Nội dung `backup/v0.6.8/`

| File | Nội dung |
|---|---|
| `database-and-originals.tar.gpg` | Dump PostgreSQL 17 (`pg_dump` custom format, chỉ đọc) + toàn bộ ảnh gốc (`storage/images`) + manifest của bản backup |
| `data-samples.tar.gpg` | Thư mục `Data/` (ảnh mẫu tham chiếu) |
| `qa-evidence.tar.gpg` | Script harness QA, kết quả benchmark, nhãn ground truth riêng tư, báo cáo READY/proof/rollback/rollout/hậu kiểm |
| `MANIFEST.json` | Mô tả, số file, SHA-256 của bản mã hóa và bản tar gốc, SHA-256 của dump |
| `SHA256SUMS` | SHA-256 của ba file `.gpg` |

Các file `.gpg` được lưu như file Git thường (mỗi file dưới 100 MB; tài khoản không còn ngân sách Git LFS).

## Khóa giải mã

- File khóa: `ocr-workspace-v0.6.8-backup.key` (chuỗi ngẫu nhiên, dùng làm passphrase cho GnuPG).
- Bản gốc nằm ngoài repository, trên máy triển khai, trong thư mục `OCR_Workspace_Secrets` của tài khoản người dùng.
- Chủ sở hữu cần lưu thêm bản sao ở nơi an toàn (trình quản lý mật khẩu hoặc thiết bị ngoại tuyến).
  Mất khóa thì không thể giải mã archive.
- Không commit khóa, không gửi khóa qua kênh chung với đường dẫn repository.

## Khôi phục

1. Clone (repository PRIVATE, cần quyền truy cập):

   ```bash
   git clone https://github.com/wynterror/OCR_NhanSu_TMN.git
   cd OCR_NhanSu_TMN
   ```

2. Kiểm tra checksum bản mã hóa:

   ```bash
   cd backup/v0.6.8 && sha256sum -c SHA256SUMS
   ```

3. Giải mã (GnuPG 2.x), đặt khóa ở đường dẫn riêng ngoài repository:

   ```bash
   for a in database-and-originals data-samples qa-evidence; do
     gpg --batch --pinentry-mode loopback --passphrase-file /duong/dan/rieng/ocr-workspace-v0.6.8-backup.key \
         -d -o "$a.tar" "$a.tar.gpg"
   done
   ```

   So `sha256sum *.tar` với `plaintext_tar_sha256` trong `MANIFEST.json`.

4. Giải nén ra thư mục làm việc **ngoài** repository (dữ liệu nhân sự không được commit lại ở dạng rõ):

   ```bash
   tar -xf database-and-originals.tar   # deployment-backup-.../{database.dump, storage/, manifest.json}
   tar -xf data-samples.tar             # Data/
   tar -xf qa-evidence.tar              # các thư mục .cache
   ```

   Kiểm tra `sha256sum database.dump` khớp `database_dump_sha256` trong manifest.

5. Khôi phục PostgreSQL vào môi trường **cô lập** (không dùng production để thử):

   ```bash
   createdb -h <host> -p <port> -U <user> ocr_restore_test
   pg_restore --exit-on-error --single-transaction --no-owner --no-privileges \
       -h <host> -p <port> -U <user> -d ocr_restore_test database.dump
   ```

   Hoặc dùng `scripts/verify_postgres17_backup.py --backup <thư mục deployment-backup>` để tự tạo PostgreSQL 17
   riêng, khôi phục, chạy migration và đối chiếu manifest.

6. Khôi phục ảnh gốc: chép `storage/images` vào `STORAGE_DIR` của môi trường mới; `storage-manifest.private.json`
   chứa SHA-256 từng ảnh để đối chiếu.

7. Dựng ứng dụng: tạo `.env` riêng (không commit) với `POSTGRES_PASSWORD` mạnh, rồi `docker compose up -d --build`.
   Migration chạy tự động khi app khởi động.

## Không có trong repository

Xem `not_in_repository` trong `MANIFEST.json`: `.venv`, cụm PostgreSQL tạm của test, backup cũ đã được thay thế,
thư mục chạy thử có bản sao ảnh, Docker image (dựng lại từ `Dockerfile`) và volume `pg_data` (khôi phục từ dump).
