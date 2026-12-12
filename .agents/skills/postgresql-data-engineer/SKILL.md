---
name: postgresql-data-engineer
description: Thiết kế hoặc review PostgreSQL, SQLAlchemy 2.x, transaction, JSONB, duplicate SHA-256, truy vấn và migration an toàn cho OCR Quyết định. Dùng khi sửa tầng dữ liệu hoặc chuẩn bị Alembic; không kích hoạt cho chỉnh giao diện hay parser không đổi lưu trữ.
---

# PostgreSQL và tính toàn vẹn dữ liệu OCR

## Xác minh hiện trạng

Đọc [app/db.py](../../../app/db.py), [app/main.py](../../../app/main.py), [app/storage.py](../../../app/storage.py), [requirements.txt](../../../requirements.txt), [docker-compose.yml](../../../docker-compose.yml), [.env.example](../../../.env.example) và [README.md](../../../README.md). Không in giá trị credentials từ môi trường/.env.

- Dùng PostgreSQL qua SQLAlchemy 2.x + psycopg 3. Không thay bằng SQLite để “test tích hợp”.
- Model `Document`, bảng `documents`: UUID; 6 trường nhân sự; `filename/image_path/content_type/size_bytes/sha256`; `raw_text/article1_text/ocr_confidence`; `ocr_json/warnings` JSONB; `status/created_at/updated_at`.
- SHA-256 UNIQUE/index và image_path UNIQUE; có index ghép `ho_ten, created_at`. Kiểm tra DB thật trước khi kết luận indexes/constraints đã tồn tại như model.
- `create_database_engine`: pool_pre_ping, pool_size=5, max_overflow=5, connect_timeout=5. Không tăng pool tùy tiện.
- `init_db` đang dùng `Base.metadata.create_all`. Alembic chưa có trong dependencies/cấu trúc project; chưa có revision history. Không gọi create_all là migration.
- `ocr_json` là snapshot lúc OCR; PATCH hiện sửa cột nhân sự/status, không cập nhật snapshot và chưa có audit history. Xác định snapshot hay dữ liệu hiện hành trước khi đề xuất đồng bộ JSONB.
- Code/cấu hình hiện có fallback credentials demo. Báo hiện trạng nếu liên quan; thay đổi mới dùng biến môi trường/secret, không sao chép các giá trị demo vào code mới.

## Ràng buộc lưu ảnh và duplicate

- Ảnh nguyên byte nằm ngoài DB: mặc định `storage/images/YYYY/MM/<sha256>.<ext>`, hoặc cùng cấu trúc dưới STORAGE_DIR. DB chỉ giữ đường dẫn tương đối/metadata; không thêm BYTEA, ảnh base64 hay blob trong JSONB.
- SHA-256 tính trên byte ảnh gốc, không trên ảnh resize/deskew. Trùng byte trả bản ghi hiện có, không OCR/tạo bản ghi mới; ảnh nhìn giống nhưng byte khác chưa được xem là trùng.
- Luồng hiện tại kiểm tra hash → lưu ảnh gốc bằng O_EXCL → OCR ngoài transaction → insert/commit; UNIQUE xử lý tranh chấp insert. Giữ OCR tốn thời gian ngoài transaction DB để tránh giữ khóa/connection lâu.
- Xét cả pre-check trùng và hai request đồng thời. Sau IntegrityError cần rollback/đóng session lỗi trước khi đọc bản ghi thắng; kiểm tra hash, ID, đường dẫn và số bản ghi bằng PostgreSQL thật.
- File và DB không cùng một ACID transaction. Phân tích lỗi ở write, OCR, insert, commit, refresh và trả response; commit thành công nhưng refresh/network lỗi không đồng nghĩa insert thất bại.
- Không xóa ảnh mà một giao dịch khác/bản ghi đã commit đang tham chiếu. Cleanup hiện có dựa vào `created` là điểm cần kiểm thử race/commit trước khi xem là bảo đảm. Khi không xác định quyền sở hữu hoặc trạng thái commit, giữ ảnh và ghi nhận orphan để đối soát thay vì xóa mù.
- Đối soát DB → `get_original_path` → ảnh tồn tại/hash khớp và ảnh → DB không tham chiếu; lập danh sách trước khi xử lý orphan. Backup phải có cả DB lẫn storage.

## Schema, validation và transaction

1. Lập diff schema và contract với caller; giữ UUID, timezone, nullability, date, constraints và trạng thái. Parser hiện dùng chuỗi rỗng cho text thiếu, Date cho phép NULL; không đổi thành null toàn hệ thống ngoài phạm vi.
2. Kiểm tra Pydantic/API và độ dài cột thật: validator PATCH hiện cho tới 1500 ký tự trong khi một số VARCHAR chỉ 250/40. Không chỉ dựa vào client validation hoặc tự cắt dữ liệu.
3. Nhóm cập nhật liên quan vào một transaction/session, rollback khi thất bại. Dùng SQLAlchemy expressions hoặc bind parameters; không ghép input vào SQL bằng f-string. Với JSONB, phân biệt replace toàn dict với mutation tại chỗ chưa được ORM theo dõi.
4. Không tự xóa/reset DB, DROP/TRUNCATE, xóa Docker volume, hoặc đổi database đích. Không chạy migration phá hủy dữ liệu khi chưa được cho phép rõ ràng cho hành động cụ thể.

## Alembic: chỉ áp dụng khi được giao triển khai migration

- Trước tiên xác minh runtime và dependency; thêm/cấu hình Alembic trong nhiệm vụ được phép. Chưa có file migration nào để giả định đã chạy.
- Trên bản sao có dữ liệu, inspect schema hiện hữu, so với Base.metadata và thiết kế baseline. Không tự `stamp head` trước khi chứng minh schema tương đương; autogenerate chỉ là bản nháp cần review.
- Ưu tiên expand → backfill theo batch → kiểm tra dữ liệu → siết constraint; đề xuất rename có bảo toàn dữ liệu thay drop/add. Đánh giá lock time, compatibility ứng dụng cũ/mới, backup/khôi phục và downgrade khả thi.
- Thử upgrade trên DB rỗng và bản sao DB có dữ liệu; đối chiếu số bản ghi, hash, null/date, UUID, JSONB và khả năng đọc lại ảnh. Không ghi “migration pass” nếu chưa chạy trên PostgreSQL thật.
- Chỉ áp dụng vào DB người dùng sau khi xác minh đích và phạm vi được phép; dừng xin phép trước thay đổi phá hủy dữ liệu. Không coi tạo skill là quyền chạy migration.

## Query và connection pool

- Lịch sử hiện `limit=200`, trần 1000, sort created_at desc, ILIKE '%q%' trên tên/công trình; chưa có offset/cursor. Khi cần phân trang, đề xuất giới hạn nhỏ, thứ tự ổn định `created_at,id` và cursor tương ứng, giữ API tương thích hoặc mô tả thay đổi.
- Không tải tất cả bản ghi để trả một trang. Export hiện lấy toàn bộ kết quả; đo riêng và đề xuất stream/batch khi có nhu cầu, không đổi chính sách xuất âm thầm.
- Dùng EXPLAIN trên truy vấn thật; EXPLAIN ANALYZE thực thi truy vấn nên chỉ chạy read-only SELECT phù hợp hoặc trên test DB. B-tree tên không mặc nhiên tăng tốc tìm chứa '%q%'; cân nhắc pg_trgm/GIN khi có dữ liệu và phép cài extension, không tự tạo mọi index.
- Tính tổng pool theo số worker/process, so với max_connections và tải; theo dõi checkout wait/timeouts, rollback/close sessions. Không giữ transaction xuyên tác vụ OCR.
- CREATE INDEX CONCURRENTLY cần xử lý ngoài transaction thông thường; đánh giá trạng thái index thất bại và kế hoạch retry, không bọc máy móc mọi DDL trong một transaction.

## Kiểm chứng và bàn giao

Chạy unit tests sẵn có bằng `python -m pytest -q` khi môi trường có dependencies; các tests hiện tại không chứng minh PostgreSQL tích hợp. Với thay đổi DB/storage, bổ sung test PostgreSQL cô lập cho insert/update, duplicate đồng thời, rollback, mất kết nối, lỗi commit/refresh và truy xuất ảnh. Migration cần test bản sao có dữ liệu.

Báo schema/query trước-sau, diff/migration reviewable, transaction/cleanup policy, index plan dựa trên bằng chứng, lệnh và DB test đã dùng (ẩn credentials), kết quả và phần chưa kiểm chứng. Không sửa DB hoặc application chỉ vì đọc skill.
