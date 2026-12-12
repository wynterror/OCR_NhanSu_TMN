# OCR Quyết định điều chuyển nhân sự

## Chọn skill theo tác vụ

Chỉ đọc skill liên quan đến công việc đang làm; không tải tất cả skill cho mọi yêu cầu.

| Tác vụ | Hướng dẫn cần đọc |
|---|---|
| Frontend, kéo thả, clipboard, HTML/CSS/JavaScript | [modern-web-guidance](.agents/skills/modern-web-guidance/SKILL.md) |
| OCR tiếng Việt, chất lượng ảnh, Tesseract, confidence | [vietnamese-ocr-engineer](.agents/skills/vietnamese-ocr-engineer/SKILL.md) |
| Cô lập Điều 1, regex và 6 trường nhân sự | [decision-kie-engineer](.agents/skills/decision-kie-engineer/SKILL.md) |
| PostgreSQL, SQLAlchemy, transaction, storage consistency, migration | [postgresql-data-engineer](.agents/skills/postgresql-data-engineer/SKILL.md) |
| Unit/regression/integration tests, benchmark và quality metrics | [ocr-qa-engineer](.agents/skills/ocr-qa-engineer/SKILL.md) |

Bốn skill mới vẫn có bản đóng gói trong `agent-skills-package/skills/`. Lịch sử: phiên tạo skill và lần Copy-Item sau đó bị từ chối ghi `.agents`, khi ấy chưa cài được. Kiểm tra ngày 2026-11-17 trong nhiệm vụ handoff xác nhận cả bốn `SKILL.md` đã có trong `.agents/skills/` và SHA-256 khớp bản đóng gói. Ưu tiên bản đã cài; nếu phiên khác không có, đọc bản đóng gói và báo đúng trạng thái. Có thể gọi bằng `$ten-skill` khi host nhận diện. Không sửa hoặc thay thế skill `modern-web-guidance`.

Khi làm việc với ứng dụng, giữ ảnh gốc ngoài database, chỉ trích dữ liệu từ Điều 1 và không suy đoán trường thiếu. Không tự xóa/reset database hoặc chạy migration phá hủy dữ liệu. Kiểm tra code và dependencies thực tế trước khi coi một khả năng là đã triển khai; báo rõ tests đã chạy và phần chưa kiểm chứng.

## Tiếp nối phiên làm việc

- Khi bắt đầu nhiệm vụ tiếp nối có liên quan, đọc [docs/SESSION_HANDOFF.md](docs/SESSION_HANDOFF.md), rồi xác minh lại source, Git, môi trường và trạng thái skill cần dùng. Handoff là bối cảnh, không tự mở rộng quyền hoặc yêu cầu chạy mọi việc tồn đọng.
- Khi kết thúc một giai đoạn, cập nhật mục tiêu, việc đã làm, file quan trọng, lệnh/tests và kết quả thực tế, lỗi/blocker và bước kế tiếp trong handoff; ghi thay đổi thực sự vào [docs/CHANGELOG.md](docs/CHANGELOG.md). Phân biệt đã kiểm chứng, chưa chạy và giả thuyết; giữ lịch sử quan trọng.
- Không ghi credentials, nội dung `.env`, ảnh hoặc OCR/thông tin nhân sự vào handoff/changelog/log được version control. Runtime/debug logs tách ở `logs/`, bị Git ignore; không bắt buộc log mọi thao tác nhỏ và không tự bật ghi log ứng dụng.
- Khi cần kiểm chứng PostgreSQL/OCR, ưu tiên `.\.venv\Scripts\python.exe scripts/verify_system.py`: runner tạo cluster, DB và ảnh test riêng. Không dùng DATABASE_URL production để bật integration tests; kết quả/giới hạn mới nhất ở handoff.
