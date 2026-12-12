# Kết quả kiểm tra Agent Skills

Ngày kiểm tra: 2026-11-17. Workspace: `D:\OCR_Quyet_Dinh`.

## Cập nhật trạng thái khi thiết lập handoff — 2026-11-17

**Cập nhật sau giai đoạn kiểm chứng:** CLI 0.169.0 đã chạy thành công version và initialize/skills-list với state chẩn đoán riêng trong `.cache`, nhận đủ 5 skill project; 2 test CLI PASS. Đây là workaround được kiểm chứng, không phải sửa Windows profile hoặc quyền ghi state người dùng gốc trong sandbox. `.venv` đã đủ dependencies; toàn bộ pytest hiện 27/27 PASS, gồm 9 integration tests. Xem [SYSTEM_VERIFICATION.md](../docs/SYSTEM_VERIFICATION.md). Nội dung các SKILL.md không được sửa.

Kiểm tra lại xác nhận cả bốn `SKILL.md` đã có trong `.agents/skills/`, đồng thời vẫn có bản đóng gói trong `agent-skills-package/skills/`. SHA-256 từng bản đã cài khớp bản đóng gói; `modern-web-guidance/SKILL.md` vẫn khớp hash được ghi dưới đây. Phiên handoff không sao chép lại hoặc thay đổi các skill.

Các đoạn “chưa cài được” bên dưới được giữ làm **lịch sử ở thời điểm tạo gói**, không còn là trạng thái cài đặt hiện tại. Chưa xác minh độc lập việc dùng từng skill qua standalone Codex CLI; `codex --version` và `codex resume --help` vẫn cảnh báo `Could not find home directory`, chưa xác minh đã khắc phục. Trạng thái mới nhất và kết quả tests nằm ở [SESSION_HANDOFF.md](../docs/SESSION_HANDOFF.md).

## Trạng thái cài đặt

Đã tạo bốn skill trong `agent-skills-package/skills/` và hướng dẫn chọn skill trong [AGENTS.md](../AGENTS.md). Chưa cài được bốn thư mục vào `.agents/skills/`: sandbox chỉ cho đọc `.agents`; thao tác ghi bị từ chối với thông báo “writing outside of the project; rejected by user approval settings”. Không thử đổi quyền, symlink hoặc ghi bằng đường vòng.

Các bản đóng gói là file hoàn chỉnh; liên kết tương đối đến code dùng cùng độ sâu thư mục với vị trí cài đích nên vẫn hợp lệ khi sao chép.

## Files và vai trò

| File | Phạm vi |
|---|---|
| [vietnamese-ocr-engineer/SKILL.md](skills/vietnamese-ocr-engineer/SKILL.md) | Chất lượng ảnh, Tesseract tiếng Việt, boxes/thứ tự dòng, confidence, preprocessing có bằng chứng và RAM/thời gian. |
| [decision-kie-engineer/SKILL.md](skills/decision-kie-engineer/SKILL.md) | Cô lập Điều 1, đánh giá sáu trường bằng ngữ cảnh nguồn, ngày sinh/ngày chuyển, null và regression. |
| [postgresql-data-engineer/SKILL.md](skills/postgresql-data-engineer/SKILL.md) | Schema/SQLAlchemy, JSONB, transaction, duplicate SHA-256, tính nhất quán file/DB, query/pool và migration bảo toàn dữ liệu. |
| [ocr-qa-engineer/SKILL.md](skills/ocr-qa-engineer/SKILL.md) | Ma trận unit/regression/integration thật, Excel/TSV, CER/WER, exact match, P/R/F1, latency và peak RAM. |

## Khảo sát source

- FastAPI/API: `app/main.py`; OCR: `app/ocr.py`; KIE: `app/parser.py`; ảnh gốc: `app/storage.py`; PostgreSQL: `app/db.py`; XLSX: `app/excel.py`.
- Test Python: `tests/test_parser.py` (8), `tests/test_export_storage.py` (4).
- Dependency khai báo: FastAPI, uvicorn, python-multipart, SQLAlchemy 2.x, psycopg 3, Pillow, pytesseract, python-dotenv, Pydantic; dev: pytest/httpx.
- Chưa khai báo OpenCV, PaddleOCR, Alembic, psutil. Chưa có migration Alembic hoặc test tích hợp OCR/PostgreSQL trong hai file Python.
- Parser hiện trả chuỗi rỗng cho field thiếu, khác semantic output null theo yêu cầu. Skill ghi rõ cần adapter/test khi thay contract, không tự sửa schema.
- Hiện parser thiếu cảnh báo riêng cho trường hợp chỉ có Điều 1 + Điều 3; confidence thấp cũng chưa tự chuyển REVIEW. Đây là khoảng trống được ghi để kiểm thử trong tác vụ triển khai sau, chưa sửa source.

## Validation đã chạy

- Đủ 4 thư mục, 4 SKILL.md, UTF-8, frontmatter YAML hợp lệ bằng parser `yaml 2.9.1`; kiểm tra duplicate keys, name khớp thư mục, tên hợp lệ và độ dài name/description, không scaffold TODO.
- Mỗi file chỉ có hai trường frontmatter chuẩn `name` và `description`; description dài 252–279 ký tự, có trigger/phạm vi riêng.
- 30 liên kết code/data trong bốn skill và 5 liên kết routing trong AGENTS.md đều tồn tại; ví dụ JSON KIE đủ sáu trường, điện thoại null và ngày chuyển đúng.
- Review nội dung: không có lệnh xóa/reset DB, migration phá hủy chưa xin phép, engine replacement tự động hoặc accuracy không có ground truth. Tách rõ capability hiện có và workflow đề xuất.
- So sánh SHA-256 toàn bộ 211 file của `modern-web-guidance`: 0 thay đổi. Hash SKILL.md: `6A42A59D15220C75AEF8D81B951BDEA9511D7F818F23B9B6EE1C46AA088CC1B1`.
- So sánh SHA-256 21 file source/frontend/tests/dependencies/cấu hình ứng dụng với snapshot đầu nhiệm vụ skills: 0 thay đổi. Không refactor ứng dụng trong nhiệm vụ này.
- Kiểm tra CLI thực tế: `codex-cli 0.169.0`, help và schema app-server có `skills/list`. Đã thử initialize + skills/list bằng protocol; app-server dừng vì `Could not find home directory` trước khi list được.
- `quick_validate.py` có sẵn của skill-creator chưa chạy được vì Python runtime thiếu PyYAML. Không giả lập PyYAML; dùng parser YAML độc lập và các kiểm tra tĩnh nêu trên.

## Chưa kiểm chứng

Chưa xác nhận runtime discovery/implicit routing hoặc thực thi prompt của bốn skill trong một phiên Codex mới. Bốn skill chưa nằm trong thư mục discovery chuẩn và app-server chưa khởi tạo được trong sandbox. Không chạy OCR, PostgreSQL hay migration khi tạo skill; không có ground truth mới để đo accuracy.

Định dạng instruction-only với name/description và vị trí discovery đích được đối chiếu với [tài liệu OpenAI về Build skills](https://learn.chatgpt.com/docs/build-skills). `agents/openai.yaml` là tùy chọn, không cần để dùng bốn skill này.

## Cài đặt và sử dụng

Khi có quyền ghi `.agents`, chạy từ root project:

```powershell
Copy-Item -Path .\agent-skills-package\skills\* -Destination .\.agents\skills\ -Recurse
```

Lệnh chỉ sao chép bốn thư mục skill mới, không có thư mục modern-web-guidance trong nguồn. Kiểm tra trước nếu tên skill đích đã tồn tại từ thay đổi khác. AGENTS.md vẫn đọc được các bản đóng gói và hướng dẫn ưu tiên bản đã cài.

Sau đó mở phiên Codex tại root project, kiểm tra `/skills` và gọi bằng `$ten-skill`. Nếu chưa thấy, khởi động lại Codex theo tài liệu chính thức. Trước khi cài, có thể yêu cầu Codex đọc trực tiếp đường dẫn SKILL.md trong gói.

Ví dụ prompt:

- `$vietnamese-ocr-engineer Chẩn đoán lỗi mất dấu ở samples/quyet_dinh_demo.png; lập baseline và đề xuất preprocessing có kiểm chứng, giữ nguyên engine và ảnh gốc.`
- `$decision-kie-engineer Review parser với ca thiếu Điều 2 nhưng có Điều 3; chỉ lấy Điều 1, nêu regression cần thêm và contract null hiện còn khác legacy.`
- `$postgresql-data-engineer Review transaction upload và tranh chấp SHA-256; đề xuất bản sửa bảo toàn ảnh và dữ liệu, chưa áp dụng migration vào DB người dùng.`
- `$ocr-qa-engineer Lập và chạy tests phù hợp cho parser/storage/Excel; tách rõ kiểm thử PostgreSQL thật và phần chưa có môi trường, không công bố accuracy khi thiếu nhãn.`
