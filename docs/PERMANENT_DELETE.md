# Xóa hẳn hồ sơ đã thu hồi

**Chính sách LAN.** Mọi client tiếp cận được ứng dụng LAN đều có thể
xóa hẳn hồ sơ đã thu hồi, kể cả xóa theo lô trong v0.4.4. Ứng dụng chạy
theo mô hình nội bộ không đăng nhập. Xác nhận là bước chống thao tác
nhầm. Client gọi API có thể tự tạo request. Trạng thái rollout xem tại
[Session handoff](SESSION_HANDOFF.md).

## Giao diện

Trong **04 — Lịch sử & danh sách → Đã thu hồi**, menu trước đây có **Xem
chi tiết**, **Xem ảnh gốc** và **Khôi phục**. Bản mới thêm **Xóa hẳn** màu
đỏ, biểu tượng thùng rác và đường phân cách. Server công bố khả năng này
cho mọi client qua `permissions.permanent_delete: true`.

Hộp thoại hiển thị người hoặc mã hồ sơ, loại tài liệu, trạng thái đã thu
hồi và khả năng xóa ảnh. Tiêu điểm ban đầu ở **Hủy**. Nhập chính xác
`XÓA VĨNH VIỄN` để mở nút xác nhận. Trong lúc gửi, các nút và ô nhập bị
khóa. Sau khi máy chủ xác nhận giao dịch, lịch sử tải lại với cùng bộ
lọc và từ khóa. Nếu trang cuối đã rỗng, giao diện lùi về trang hợp lệ.

### Chọn và xóa theo lô

- Checkbox đầu bảng chỉ chọn những hồ sơ đã thu hồi trên trang hiện tại.
  Checkbox hiển thị trạng thái chọn một phần khi chỉ chọn một số dòng.
- Khi có hồ sơ ở nhiều trang, nút **Chọn tất cả N hồ sơ khớp bộ lọc**
  yêu cầu server chốt danh sách UUID theo bộ lọc. Nút chỉ dùng khi số
  kết quả tối đa 100. Nếu vượt giới hạn, hãy thu hẹp tìm kiếm hoặc chọn
  từng trang. **Bỏ chọn tất cả** hủy lựa chọn hiện tại.
- Đổi bộ lọc, từ khóa, trang hoặc bấm **Làm mới** sẽ bỏ lựa chọn.
  **Xóa hẳn N hồ sơ đã chọn** mở hộp thoại với số hồ sơ và số ảnh dự
  kiến dọn. Số ảnh là ước tính dựa trên tham chiếu lúc xem trước.
  Nhập `XÓA VĨNH VIỄN`, rồi xác nhận. Kết quả hiển thị số hồ sơ đã xóa,
  số hồ sơ chưa xóa, số ảnh chờ dọn và mã lô.

### API theo lô

- `POST /api/permanent-deletions/batches/preview` nhận `items` gồm
  `{id, revoked_at}` hoặc `match` gồm `{q, document_type}`. Server chỉ
  xét hồ sơ đã thu hồi, giới hạn 100 UUID riêng biệt và chốt mã lô trong
  10 phút. Danh sách thấy khi xem trước vẫn là phạm vi commit dù sau
  đó xuất hiện hồ sơ mới khớp bộ lọc.
- `POST /api/permanent-deletions/batches/{id}/commit` nhận
  `{"confirmation":"XÓA VĨNH VIỄN"}`. Server khóa lô rồi khóa hồ sơ theo
  thứ tự UUID. Nếu thiếu hồ sơ hoặc lần thu hồi đã đổi, trả `409` và
  hủy cả giao dịch. Bản xem trước hết hạn trả `410` nếu vẫn còn lưu.
  Lỗi khóa hoặc DB có thể trả `503`. Kiểm tra trạng thái hoặc gửi lại
  cùng mã lô khi kết quả request chưa rõ.
- `GET /api/permanent-deletions/batches/{id}` đọc kết quả lô đã commit.
  Gửi lại commit trả các biên nhận hiện có. `202` nghĩa là giao dịch DB
  đã hoàn tất và còn ảnh `PENDING`. Dùng UUID trong `results` với
  `POST /api/permanent-deletions/{document_id}/retry` để thử dọn lại ảnh.

Migration 5 thêm bảng `document_deletion_batches`. Lô đã commit giữ UUID
và phiên bản thu hồi đã xác nhận. Các lần xem trước dọn giới hạn số lô
nháp quá hạn. Preview và commit có giới hạn thời gian chờ khóa và truy
vấn. Cleanup bắt đầu từng ảnh trong khoảng 3 giây sau commit. Biên nhận
giữ các ảnh chưa xử lý hết để người vận hành retry.

## API và quyền

- `DELETE /api/documents/{id}/permanent` nhận JSON có `confirmation` và
  `revoked_at` đúng theo lần thu hồi hiển thị. `403` khi yêu cầu thiếu
  xác nhận cùng nguồn, `404` khi UUID không còn tồn tại,
  `409` khi hồ sơ còn hiệu lực hoặc lần thu hồi đã đổi, `422` khi body sai.
- `GET /api/permanent-deletions/{id}` đọc biên nhận đã xóa. `POST
  /api/permanent-deletions/{id}/retry` thử dọn lại ảnh, có thể gọi lặp.
  Cả hai dùng được từ LAN. Biên nhận API trả UUID, thời gian và trạng thái
  dọn ảnh kèm mã lỗi nếu có.
- `actor_id` trong biên nhận được server đặt thành `ANONYMOUS_LAN`.
  Trường này biểu thị chế độ vô danh của prototype. Không lưu danh tính
  do client tự khai và không thể quy thao tác cho một người cụ thể.
- Các request thay đổi dữ liệu yêu cầu `X-OCR-Action: permanent-delete`
  và Origin cùng nguồn. Nếu browser gửi `Sec-Fetch-Site`, giá trị phải là
  `same-origin`. Hai kiểm tra này và chuỗi xác nhận hạn chế thao tác
  nhầm từ trình duyệt. Client gọi API trực tiếp có thể tự tạo các header
  và xác nhận, nên ranh giới truy cập thực tế là mạng nội bộ.

## PostgreSQL và ảnh

Migration 4 thêm bảng `document_permanent_deletions`. Dòng hồ sơ bị
khóa bằng `FOR UPDATE`, cùng khóa với Khôi phục. Một transaction xóa audit
cấp bậc và lịch sử Thu hồi/Khôi phục theo đúng UUID, xóa hồ sơ chứa OCR và
các trường nghiệp vụ, rồi ghi biên nhận có UUID, `ANONYMOUS_LAN` và thời
điểm xóa. Lỗi trong giao dịch bảo toàn hồ sơ, audit và ảnh.
Yêu cầu lặp trả `404` sau khi hồ sơ đã bị xóa.

Sau commit, cleanup khóa biên nhận và SHA-256 bằng advisory lock của
PostgreSQL. Upload sử dụng cùng khóa khi ghi file và gắn tham chiếu. Nếu
còn tham chiếu theo đường dẫn hoặc SHA-256, cleanup giữ ảnh. Với ảnh
không còn tham chiếu, cleanup xác minh cấu trúc đường dẫn trong storage,
kiểu file, symlink/reparse point và SHA-256 trước khi xóa từng file.

| Kết quả | Ý nghĩa |
|---|---|
| `200 DELETED` | Hồ sơ và ảnh gốc đã được xóa. |
| `200 MISSING` | Hồ sơ đã được xóa. Ảnh gốc đã vắng mặt. |
| `200 RETAINED_SHARED` | Hồ sơ đã được xóa. Ảnh còn tham chiếu. |
| `202 PENDING` | Hồ sơ đã được xóa. Cần kiểm tra biên nhận và thử dọn lại ảnh. |

Với `PENDING`, lưu mã biên nhận hiển thị, dùng API đọc trạng thái và xử
lý mã lỗi trước khi retry. `INVALID_ORIGINAL` cần đối chiếu đường dẫn
và hash bằng quy trình vận hành có quyền. `FILESYSTEM_ERROR` cần kiểm
tra quyền ghi, khóa file và storage. `CLEANUP_NOT_VERIFIED` cần đọc
lại trạng thái sau khi PostgreSQL ổn định. Dữ liệu path/hash phục vụ retry
được xóa khỏi biên nhận khi cleanup kết thúc. Việc retry hiện do người
vận hành thực hiện. Kho ảnh cần quyền ghi giới hạn cho tiến trình ứng dụng.

Xóa hẳn áp dụng cho dữ liệu đang phục vụ. Bản sao trong backup và WAL chịu
chính sách lưu trữ riêng. Cần chính sách cho cả dữ liệu trong backup và
thời gian giữ biên nhận trước khi đưa nghiệp vụ vào sử dụng. Rollback image
chỉ khôi phục phần mềm, việc khôi phục hồ sơ đã xóa cần quy trình phục hồi
dữ liệu riêng. Trước mỗi rollout, tạo backup mới, kiểm tra restore/migration
trên PostgreSQL 17 cô lập và kiểm chứng rollback image. Giới hạn web trong
phạm vi LAN được phép và tránh publish ứng dụng ra Internet.
