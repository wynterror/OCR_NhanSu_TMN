# OCR Workspace — Quản lý tài liệu nhân sự, Prototype v0.6.10

**2026-11-30 — v0.5.3 đã nghiệm thu Docker LAN** tại <http://192.168.2.188:8001>.
Trong **01 — Tải ảnh tài liệu**, đặt tiêu điểm ngoài ô nhập và bấm
**Ctrl+V** để thêm ảnh vào danh sách. Có thể copy từng ảnh rồi dán nhiều
lần. Sau cùng, bấm **Nhận diện tất cả N ảnh** một lần. Edge và Chrome
trên máy chủ cũng đã nhận hai PNG được copy cùng lúc từ Windows Explorer.
Nếu trình duyệt không cung cấp tệp hoặc không đọc được TIFF từ clipboard,
dùng **Thêm ảnh** hoặc kéo thả. Xem [kết quả kiểm chứng](docs/SYSTEM_VERIFICATION.md).

**2026-11-30 — v0.5.2 đã nghiệm thu Docker LAN** tại <http://192.168.2.188:8001>.
Trong bước **01 — Tải ảnh tài liệu**, bấm **Chọn ảnh** và dùng Ctrl hoặc
Shift để chọn nhiều tệp, hoặc kéo thả tệp vào vùng tải lên. Bấm **Thêm ảnh**
để bổ sung tệp vào ảnh đang xem hoặc danh sách chờ. **Đổi ảnh** thay
ảnh đang xem. Chọn tối đa 20 ảnh rồi bấm **Nhận diện tất cả N ảnh** một lần.
Tiến độ và kết quả hiển thị cho từng ảnh. Có thể mở, chỉnh sửa hoặc thử
lại từng mục. Xem [kết quả kiểm chứng](docs/SYSTEM_VERIFICATION.md).

**2026-11-30 — v0.5.1 đã nghiệm thu Docker LAN.** Bổ nhiệm dùng 8 cột Excel và giữ riêng ngày ký
với ngày hiệu lực. Nút **Nhận diện tất cả N ảnh** xử lý hàng đợi đến 20 ảnh.
Có thể bỏ ảnh chờ, thử lại riêng ảnh lỗi và khôi phục hàng đợi khi tải lại
cùng tab. Trình duyệt dọn các mục hết hạn khi mở lại trang hoặc khi người
dùng chọn **Bắt đầu lượt mới**.

**2026-11-30 — v0.5.0 đã nghiệm thu Docker LAN** tại <http://192.168.2.188:8001>.
Bản này kích hoạt mục Bổ nhiệm hiện có và xử lý tối đa 20 ảnh trong một lượt.
Mở từng hồ sơ từ danh sách kết quả ở bước 01 để đối chiếu và lưu ở bước 03.
Số quyết định hoặc ngày ký viết tay đọc chưa chắc cần đối chiếu ảnh gốc.
Excel có ba sheet Bổ nhiệm, Điều chuyển và Nhân viên mới với 9/7/5 cột.
Xem [kết quả kiểm chứng](docs/SYSTEM_VERIFICATION.md).

**2026-11-30 — v0.4.5 đã nghiệm thu Docker LAN** tại <http://192.168.2.188:8001>.
OCR Nhân viên mới giới hạn ứng viên theo khung thông tin và nhận diện thêm
chức vụ trên poster chữ nghệ thuật. Cấp bậc khớp mapping được tự chọn dưới
dạng đề xuất. Khi chức vụ cần REVIEW, giao diện yêu cầu đối chiếu trước khi
xác nhận. Upload trùng SHA-256 mở hồ sơ đã lưu. Xem [benchmark](docs/EMPLOYEE_OCR_V045.md).

**2026-11-28 — v0.4.4 đã nghiệm thu Docker LAN** tại <http://192.168.2.188:8001>.
Trong **04 — Lịch sử & danh sách → Đã thu hồi**, có thể chọn hồ sơ trên
trang hoặc chọn toàn bộ kết quả khớp bộ lọc, tối đa 100 hồ sơ mỗi lô.
Để xác nhận xóa, nhập `XÓA VĨNH VIỄN`. Xem
[bàn giao](docs/SESSION_HANDOFF.md) và [API theo lô](docs/PERMANENT_DELETE.md).

**2026-11-28 — v0.4.3 đã nghiệm thu Docker LAN** tại <http://192.168.2.188:8001>.
Trong **04 — Lịch sử & danh sách → Đã thu hồi**, mở menu ba chấm, chọn
**Xóa hẳn** và nhập `XÓA VĨNH VIỄN`. Mọi client truy cập được web LAN
có thể dùng chức năng này. Biên nhận ghi `ANONYMOUS_LAN`. Chỉ sử dụng
trong mạng nội bộ được phép. Xem [quy trình và API](docs/PERMANENT_DELETE.md).

**2026-11-27 — v0.4.2 đã nghiệm thu Docker LAN** tại <http://192.168.2.188:8001>.
OCR hỗ trợ vùng tên/chức vụ nền vàng, viền trắng, chữ xanh. Nhân viên QA - QC
và Nhân viên giám sát có chức vụ đủ bằng chứng tự chọn cấp 5 dưới dạng đề xuất.
Người dùng xác nhận trước khi đưa vào Excel. Xem [báo cáo](docs/EMPLOYEE_OCR_V042.md).

**2026-11-27 — v0.4.1 đã nghiệm thu Docker LAN** tại <http://192.168.2.188:8001>.
OCR Nhân viên mới hỗ trợ thêm bố cục tên và chức vụ nằm ngoài khung. Nếu chữ
nghệ thuật chưa đủ bằng chứng, trường tên để trống và hồ sơ cần REVIEW. Grade
được đề xuất từ chức vụ đã đọc đáng tin cậy. Ngày gia nhập cần ngày được ghi
rõ theo ngữ cảnh gia nhập. Ảnh trùng SHA mở lại hồ sơ đã lưu. Xem
[benchmark, kiểm thử và rollback](docs/PROMINENT_POSTER_OCR.md).

**2026-11-27 — v0.4.0 đã nghiệm thu Docker LAN:** <http://192.168.2.188:8001>.
Nhân viên mới có **Họ tên, Chức vụ, Cấp bậc, Ngày gia nhập**; desktop có ảnh đối
chiếu và form hai bên, mobile một cột. Cấp bậc theo `tmn-grade-v1` là đề xuất cho
đến khi nhấn **Xác nhận cấp bậc → Lưu thay đổi**. Chọn thủ công có nguồn MANUAL
và audit; chức vụ đổi yêu cầu xác nhận lại, không ghi đè cấp thủ công. Có thể lưu
bản nháp REVIEW. Không phân cấp theo thiết kế poster.

Lịch sử Nhân viên mới có tám cột. Excel vẫn ba sheet: Bổ nhiệm trống, Điều chuyển
**7 cột**, Nhân viên mới **5 cột** gồm cấp bậc; Copy TSV cùng thứ tự. Hồ sơ đã thu
hồi hoặc cấp chưa xác nhận không vào Excel chính thức. **Hồ sơ cũ không tự
backfill**: cần kiểm tra/xác nhận cấp trước khi xuất Nhân viên mới.

Migration3 chỉ cộng thêm nullable columns/audit. Bảo toàn43 hồ sơ/35 audit thu
hồi/44 file ảnh, không thêm test record vào production. Full321 pytest PASS PG17
riêng; Edge49/Chrome49 PASS mỗi browser, E2E Edge/API/PG17 thật trên stack giả lập
riêng PASS. Live LAN chỉ nghiệm thu GET/SELECT từ máy chủ, chưa xác minh lại máy
khác/VLAN. Chưa có auth/HTTPS, chỉ prototype nội bộ.

Hướng dẫn mapping, API, migration, backup/rollback và file thay đổi:
[EMPLOYEE_GRADE.md](docs/EMPLOYEE_GRADE.md). Tiếp nối:
[SESSION_HANDOFF.md](docs/SESSION_HANDOFF.md). **Không tái dùng READY cũ.**
Các checkpoint bên dưới giữ làm lịch sử; nghiệp vụ hiện tại theo v0.4.0.

**Mới nhất 2026-11-21: v0.3.3 đã nghiệm thu Docker LAN** tại <http://192.168.2.188:8001>. Ranking OCR nhân viên mới kiểm tra nguyên field trong khung, không ưu tiên tuyệt đối ngôn ngữ, không để confidence0/unknown thắng vì source. Model ROI có SHA-256 cố định và runtime certification; OCR Điều1/model toàn ảnh giữ nguyên.

Trên bốn poster đầy đủ: Docker tên1/4→2/4, chức vụ3/4→4/4, ngày4/4; output sau sửa khớp Windows trên4 mẫu. Không leakage/missing; cả4 vẫn REVIEW khi candidate mâu thuẫn. Hai tên chưa exact nên vẫn cần đối chiếu, không tự đoán dấu. Full253 pytest PASS PG17 riêng, Edge45/Chrome45 PASS; nghiệm thu API ghi dữ liệu chỉ ở DB/container riêng. Production chỉ đọc: giữ38 hồ sơ/35 audit/39 file, không thêm test record. Excel3 sheet/7+4 cột và Thu hồi/Khôi phục giữ nguyên.

Chi tiết root cause, môi trường/hash model, thuật toán, benchmark, file thay đổi, bằng chứng triển khai và giới hạn: [CANDIDATE_RANKING.md](docs/CANDIDATE_RANKING.md). Hồ sơ/ảnh trùng SHA đã lưu giữ kết quả cũ; không tự OCR lại. Bấm **Xem khung thông tin**, đối chiếu ảnh gốc rồi sửa/xác nhận theo quy trình. Không dùng READY cũ để deploy lại.

Các checkpoint v0.3.1/v0.3 bên dưới là lịch sử.

**Bản sửa UI/classification đã deploy và nghiệm thu ngày2026-11-21:** <http://192.168.2.188:8001>, health v0.3.1. Reload trang: luồng DOM thật **01 Tải ảnh →02 Phân loại →03 Kết quả/lưu →04 Lịch sử cuối trang**. Header gọn, bỏ dashboard đẩy upload xuống dưới; CSS/JS có asset hash và HTML no-store. Ảnh mới reset ID/fields/type/source/lifecycle; UNKNOWN không báo SUCCESS hoặc mặc định form Điều chuyển. NEW_EMPLOYEE chỉ3 trường; không bắt xác nhận lại khi type đã confirmed.

Regression186 pytest PASS private PG17.12; Edge/Chrome43 tests PASS mỗi browser. Hai ảnh thật Data/anh.jpg và Data/chao_mung.png phân loại đúng qua Docker readonly probe; dấu OCR tên/chức vụ poster còn cần đối chiếu. Audit bảo toàn21 hồ sơ/17 audit/22 file trước rollout; thêm2 fake revoked. Chi tiết root cause, screenshots, tests và report thực tế ở [UI_CLASSIFICATION_FIX.md](docs/UI_CLASSIFICATION_FIX.md). Các checkpoint v0.3 bên dưới giữ làm lịch sử; không dùng READY cũ để deploy lại.

**Đã triển khai Docker LAN ngày 2026-11-21:** mở <http://192.168.2.188:8001> và tải lại trang để nhận dashboard mới. Health v0.3.0/PostgreSQL17.12 Healthy. Bảo toàn18 hồ sơ/19 file/10 audit trước deploy; thêm2 hồ sơ giả lập giữ thu hồi. Không xóa DB/volume/ảnh.

Phân loại trước extraction, giữ nguyên parser Điều1; thêm nhân viên mới3 trường và UNKNOWN/REVIEW/manual confirmation. Excel mặc định **3 sheet**: Bổ nhiệm trống, Điều chuyển7 cột, Nhân viên mới4 cột; chỉ xuất active đủ thông tin hoặc đã xác minh. Không Email nghiệp vụ. Chọn loại khi Copy TSV; cột điện thoại Excel đích nên định dạng Text.

Chi tiết kiến trúc/schema/API/Excel/QA/backup/rollback: [OCR_WORKSPACE.md](docs/OCR_WORKSPACE.md). Full180 tests PG17 PASS; Edge/Chrome31 tests mỗi browser PASS. Chưa poster thật/corpus accuracy, chưa auth/HTTPS; chỉ nội bộ được phép, chưa chứng minh remote/VLAN. [SESSION_HANDOFF.md](docs/SESSION_HANDOFF.md) là trạng thái mới nhất; ghi chú v0.2 dưới đây giữ lịch sử. **Không tái sử dụng READY cũ.**

**Thu h?i/Kh?i ph?c ?? ch?y tr?n Docker LAN (2026-11-18 14:31):** m? <http://192.168.2.188:8001> v? t?i l?i trang n?u ?ang gi? cache. OpenAPI/API/giao di?n Edge th?t ?? nghi?m thu;17 h? s?/18 file g?c b?o to?n, gi? th?m1 h? s? gi? l?p ?? thu h?i. Full141 tests PASS tr?n PostgreSQL17.12 ri?ng, backup/rollback boot ???c ki?m ch?ng. B?o c?o v? v?n h?nh an to?n t?i [docs/ROLLBACK_READINESS.md](docs/ROLLBACK_READINESS.md). Kh?ng ch?y l?i READY c? ho?c d?ng l?nh c?i m?i b?n d??i ?? n?ng instance c? d? li?u m? b? qua guard. Prototype v?n ch?a auth/HTTPS, ch? n?i b?.


Ứng dụng chạy trên **Windows/Docker Desktop**, đọc ảnh Quyết định (Điều 1/Điều 2/Điều 3), chỉ trích thông tin **Điều 1**, lưu ảnh gốc trên ổ cứng, lưu bản ghi và văn bản OCR vào **PostgreSQL**.

**Phạm vi cập nhật 2026-11-18: prototype nội bộ công ty, không triển khai Internet.** Theo yêu cầu hiện tại chưa xây đăng nhập/phân quyền; bất kỳ người nào truy cập được ứng dụng đều có thể thu hồi/khôi phục, không có danh tính thao tác đã xác minh. Chưa có HTTPS hoặc CIDR/VLAN được IT duyệt; đây chưa phải cấu hình production. Báo cáo mạng ngày 17 và phương án IT ở [docs/LAN_DEPLOYMENT.md](docs/LAN_DEPLOYMENT.md); chức năng mới và migration ở [docs/REVOCATION.md](docs/REVOCATION.md).

## Khởi động nhanh (Windows + Docker Desktop)

1. Cài Docker Desktop (WSL2 hoạt động); khởi động Docker Desktop.
2. Giải nén ZIP. Mở thư mục `OCR_Quyet_Dinh_v0.2`.
3. Nhấp đúp `start_windows.bat` hoặc chạy trong PowerShell:

```powershell
if (-not (Test-Path -LiteralPath '.env')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}
# Tùy chọn: sửa mật khẩu trong .env trước lần chạy đầu tiên
# Lưu ý: DB đã tạo bằng mật khẩu cũ trong volume không tự đổi khi chỉ sửa .env
docker compose up -d --build
```

4. Compose hiện tại dùng <http://127.0.0.1:8001>. Tại `http://127.0.0.1:8001/api/health` sẽ có `"database": "postgresql:ok"` và `"ocr": "ready"` khi hoạt động. `start_windows.bat` hiện vẫn mở nhầm cổng 8000; sau khi chạy, mở thủ công URL 8001. Python chạy trực tiếp vẫn dùng cổng 8000.

**Không cần cài Tesseract trên Windows khi chạy toàn bộ bằng Docker**: image Python đã cài tiếng Việt + tiếng Anh. Docker Compose khai báo PostgreSQL phiên bản 17, Tesseract và FastAPI. App hiện publish `0.0.0.0:8001:8000`; PostgreSQL chỉ publish `127.0.0.1:5433:5432` (cổng DB có thể đổi qua POSTGRES_PORT). Đây chưa phải cấu hình cô lập localhost. Phương án thu hẹp binding về `127.0.0.1:8001:8000` khi thử nghiệm nằm trong runbook; phiên kiểm tra này chưa sửa Compose hoặc recreate container.

Máy chủ hiện có IP **192.168.2.188/22**, card Wi-Fi vật lý Intel; URL LAN đã kiểm tra trên host là `http://192.168.2.188:8001`. Người dùng báo “Đã ok” khi được yêu cầu thử health từ máy khác; chưa có VLAN/response chi tiết. Chưa xác nhận truy cập nhiều VLAN hoặc toàn công ty. Không dùng IP WSL/Docker `172.25.0.1` làm địa chỉ máy chủ. Subnet phát hiện `192.168.0.0/22` **không đồng nghĩa đã được IT cấp phép**.

**Chạy Python Windows cùng PostgreSQL có sẵn (không Docker):** dùng pgAdmin tạo role/database như bên dưới, sửa `.env` URL (ví dụ port 5432), rồi chạy `start_python_windows.bat`. Nếu muốn dùng PostgreSQL trong Docker nhưng ứng dụng Python local, dùng `start_dev_windows.bat`. Cần cài thêm Tesseract 5 cùng tệp `vie.traineddata` và `eng.traineddata`. Đường dẫn mặc định: `C:\Program Files\Tesseract-OCR\tesseract.exe`. Có thể chỉ rõ qua biến `TESSERACT_CMD`.

### Tùy chọn: PostgreSQL đã cài trực tiếp trên Windows

Trong pgAdmin, đăng nhập tài khoản quản trị và chạy:

```sql
CREATE ROLE ocr_user LOGIN PASSWORD '<MAT_KHAU_MANH>';
CREATE DATABASE ocr_decisions OWNER ocr_user;
```

Sửa `.env` thành `DATABASE_URL=postgresql+psycopg://ocr_user:<MAT_KHAU_MANH>@127.0.0.1:5432/ocr_decisions` rồi chạy `start_python_windows.bat`. Nếu role đã có, không cần tạo lại. Nhớ đổi mật khẩu demo trước khi sử dụng dữ liệu thật.

## Sử dụng

- Kéo ảnh Quyết định vào giao diện, hoặc copy ảnh màn hình rồi `Ctrl+V` (không phải paste khi con trỏ đang nhập trong input).
- Nhấn **Nhận diện & lưu Quyết định**. Ảnh gốc lưu vào `storage/images/YYYY/MM/<sha256>.png` (hoặc đuôi ảnh tương ứng).
- Chỉ Điều 1 được phân tích; Điều 2 và Điều 3 được bỏ qua. Trường không xác định để trống, trạng thái `REVIEW`.
- Kiểm tra và sửa tên, chức vụ, số điện thoại, công trình và ngày. Nhấn **Lưu chỉnh sửa PostgreSQL**.
- Nhấn **Copy dòng Excel**, **Copy toàn bộ** hoặc **Xuất .xlsx**. Thứ tự 7 cột như ảnh mẫu; số điện thoại là dạng văn bản để giữ số 0 đầu.
- Lịch sử hiển thị tối đa 1.000 dòng mới nhất (lọc theo họ tên/công trình và hiệu lực). Copy toàn bộ lấy tối đa 1.000 bản ghi đang có hiệu lực khớp tìm kiếm; XLSX lấy mọi bản ghi đang có hiệu lực khớp tìm kiếm, không giới hạn 1.000. Cả hai luôn bỏ bản ghi đã thu hồi, kể cả khi xem Tất cả.
- Upload lại **chính file ảnh gốc** sẽ được nhận diện là trùng SHA-256 và không tạo bản ghi mới. Nếu ảnh có byte khác, dù nhìn giống nhau, vẫn là bản ghi khác.

### Thu hồi / khôi phục Quyết định

- Nhấn **Thu hồi** trên dòng lịch sử hoặc **Thu hồi Quyết định** trong chi tiết; nhập lý do bắt buộc, tối đa 2.000 ký tự và chọn **Xác nhận thu hồi**. Hủy/Escape không gửi thao tác.
- Bản ghi đã thu hồi giữ nguyên ảnh, SHA-256, OCR JSON và trạng thái SUCCESS/REVIEW/VERIFIED; chỉ thêm metadata thu hồi và sự kiện lịch sử. Bản ghi đó không sửa được và không vào Copy/XLSX mặc định.
- Chọn bộ lọc **Đã thu hồi** hoặc **Tất cả** để tra cứu; mở chi tiết để xem lý do/thời gian/lịch sử (100 sự kiện gần nhất). Nhấn **Khôi phục**, xác nhận để hiệu lực trở lại. Lý do thu hồi cũ vẫn nằm trong lịch sử.
- Upload lại ảnh đã thu hồi chỉ mở bản ghi cũ kèm thông báo, **không tự khôi phục**. Không có chức năng xóa vật lý bản ghi hoặc ảnh.
- `revoked_by` và actor trong lịch sử luôn `null` vì chưa đăng nhập; kiểm tra cùng nguồn của API không thay thế authentication/authorization. Hướng dẫn cập nhật container và các giới hạn ở [REVOCATION.md](docs/REVOCATION.md).

## Kiến trúc

```text
Frontend (Kéo thả / Ctrl+V)
    ↓ POST /api/documents
FastAPI → verify ảnh → Tesseract OCR (vie+eng) → tách Điều 1 → KIE regex
    ├── File Storage: storage/images/YYYY/MM/<sha256>.<ext>  (binary)
    └── PostgreSQL: documents (metadata, text, fields, image_path)
                         ↓
            API lịch sử / lưu chỉnh sửa / xuất xlsx
```

PostgreSQL được truy cập bằng SQLAlchemy 2.x + psycopg 3; không sử dụng SQLite và không lưu BLOB ảnh vào DB. Khi startup, app tạo bảng còn thiếu và chạy migration cộng thêm có version trong [app/schema_migrations.py](app/schema_migrations.py), trong một transaction; không dùng create_all để giả định đã nâng schema cũ. Kết quả OCR gồm `raw_text`, `article1_text`, `ocr_json` (JSONB snapshot), `status`, `warnings`, `ocr_confidence` và các trường nhân sự. `sha256` có UNIQUE INDEX; tên có chỉ mục hỗ trợ lọc. Ảnh được truy xuất bằng ID thông qua endpoint thay vì path do người dùng cung cấp.

## API

| Method | Endpoint | Mục đích |
|---|---|---|
| GET | `/api/health` | Kiểm tra PostgreSQL và OCR tiếng Việt |
| POST | `/api/documents` | Multipart upload ảnh + OCR + lưu |
| GET | `/api/documents?q=&limit=200&state=active` | Lịch sử; state active/revoked/all, mặc định active; tổng khớp lọc và số đang có hiệu lực |
| GET | `/api/documents/{uuid}` | Chi tiết Quyết định |
| GET | `/api/documents/{uuid}/image` | Xem ảnh gốc |
| PATCH | `/api/documents/{uuid}` | Cập nhật 6 trường nhân sự đã kiểm tra |
| POST | `/api/documents/{uuid}/revoke` | Thu hồi, JSON reason bắt buộc; header X-OCR-Action: confirm |
| POST | `/api/documents/{uuid}/restore` | Khôi phục, JSON {}; cùng header xác nhận |
| GET | `/api/export.xlsx?q=` | Xuất đúng 7 cột, chỉ bản ghi đang có hiệu lực |

## Database và lưu trữ

- PostgreSQL volume Docker `pg_data` chứa dữ liệu DB, độc lập với thư mục ảnh.
- File gốc lưu trong thư mục `storage` nằm trong project. Không nén/ghi đè ảnh nguyên bản.
- `SHA-256` chống upload trùng byte; không phải hệ thống so khớp ảnh tương tự.
- **Sao lưu phải gồm cả hai phần**: PostgreSQL và `storage/images`.
- Quy trình backup: xem [runbook](docs/LAN_DEPLOYMENT.md#backup-và-khôi-phục). Dùng pg_dump custom format vào file trong container rồi `docker compose cp` ra nơi backup được IT duyệt; tránh redirect binary bằng `>` trong Windows PowerShell 5.1. Sao lưu đồng bộ DB và ảnh trong cửa sổ tạm dừng ghi đã được duyệt; chưa thực hiện backup/restore trong phiên kiểm tra này.
- Dừng dịch vụ: `docker compose down` (không thêm `-v`, vì `-v` **xóa volume PostgreSQL**).
- PostgreSQL cổng `5433` trên host để tránh xung đột PostgreSQL mặc định `5432`.

## Trạng thái OCR và giới hạn

- `SUCCESS`: lấy được các trường bắt buộc, đồng thời tách được Điều 1 trước Điều 2.
- `REVIEW`: thiếu Điều 1 / Điều 2 hoặc một trường bắt buộc; không đoán nội dung.
- `VERIFIED`: người dùng đã kiểm tra và lưu đầy đủ các trường bắt buộc.
- Không trích ngày sinh thành ngày điều chuyển; chỉ dùng dấu hiệu `kể từ ngày` / `từ ngày` sau cụm điều chuyển.
- Ảnh crop chỉ Điều 1 vẫn xử lý được, nhưng đánh dấu REVIEW vì không thấy Điều 2.
- Nếu engine OCR bị lỗi, ảnh gốc vẫn được lưu và bản ghi được đánh dấu REVIEW để nhập/chỉnh sửa thủ công.
- **Prototype rule-based** phù hợp các mẫu câu tương tự ảnh tham khảo; nếu văn bản khác mẫu, cần chỉnh thêm regex hoặc triển khai KIE tốt hơn.
- Thông số: tối đa 15 MB/ảnh, 20 triệu pixel, timeout OCR 50s; OCR chạy theo yêu cầu, chưa có queue/batch hoặc worker riêng.
- **Chưa triển khai authentication/authorization, encryption, audit chỉnh sửa OCR hoặc chính sách xóa ảnh.** Đã có lịch sử thu hồi/khôi phục nhưng chưa xác minh người thao tác, không phải audit chống giả mạo. Chỉ dùng trên máy cá nhân hoặc mạng nội bộ được kiểm soát, **không expose trực tiếp ra Internet**. Production cần đăng nhập, phân quyền, HTTPS, audit có danh tính, background task queue, quy trình migration/backup và data retention; runner migration hiện tại chưa phải Alembic.

## Kiểm thử

```powershell
python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe scripts/verify_system.py
```

Bộ test kiểm tra OCR/parser/Excel/storage, thu hồi/khôi phục, concurrency, rollback/audit và migration có dữ liệu. Runner tạo PostgreSQL test riêng tại localhost/cổng ngẫu nhiên, không dùng database Docker đang chạy và không xóa dữ liệu cũ. Cần PostgreSQL binaries và Tesseract trên Windows theo [SYSTEM_VERIFICATION.md](docs/SYSTEM_VERIFICATION.md); không bắt buộc Docker cho runner này. `python -m pytest -q` trực tiếp sẽ skip integration khi không có URL/run marker test. Test browser dùng Playwright, xem [hướng dẫn thu hồi](docs/REVOCATION.md#kiểm-thử).

## Gợi ý mở rộng

Khi cần xử lý hàng nghìn ảnh: thay thư mục ảnh bằng S3/MinIO, PostgreSQL giữ metadata; thêm queue OCR background, connection pooling, index truy vấn và công cụ tìm kiếm. Vẫn giữ API cơ bản.
