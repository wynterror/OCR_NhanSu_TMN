# Thu hồi / khôi phục Quyết định — prototype nội bộ

**2026-11-28:** Thu hồi/Khôi phục vẫn là luồng hiệu lực. Theo chính sách
v0.4.3, client LAN có thể [Xóa hẳn hồ sơ đã thu hồi](PERMANENT_DELETE.md)
sau khi xác nhận. Xem [Session handoff](SESSION_HANDOFF.md) để biết bản đang chạy.

**Deployment SUCCESS 2026-11-18 14:31:** app m?i/migration1, OpenAPI revoke/restore v? Edge LAN/fake lifecycle/TSV/XLSX PASS;17 h? s?/18 file g?c b?o to?n. Full141 PASS PostgreSQL17.12 ri?ng. Gi? strict guards, ?? x? l? Desktop labels/PS stderr/Compose namespace. Xem [ROLLBACK_READINESS.md](ROLLBACK_READINESS.md). C?c tr?ng th?i ch?a deploy b?n d??i l? l?ch s?; READY ?? d?ng kh?ng ???c ch?y l?i.


**Cập nhật debug 2026-11-18:** CPU hang inspector đã sửa và chạy Docker thật PASS; chưa xác minh rollback/deploy. Guard còn phát hiện User null/empty; backup16/17 đã cũ so với live17 bản ghi/18 file (dữ liệu/ảnh cũ giữ fingerprint/hash). Chỉ chạy [chẩn đoán riêng](POWERSHELL_DIAGNOSTICS.md) ở bước này; không rebuild/migrate trước backup mới và rollback verification đầy đủ. Tests PowerShell có29 PASS, không gọi là full suite mới hoặc deployment SUCCESS.

Ngày triển khai source: 2026-11-18. Theo yêu cầu cập nhật: chưa xây đăng nhập/phân quyền, không triển khai Internet. Chưa rebuild container LAN hoặc áp dụng migration lên database đang chạy trong phiên agent.

**Pre-deploy mới nhất:** operator đã commit nhưng verification thất bại, web chưa có Thu hồi vì chưa rebuild. Chưa kết luận predicate sai khi log/Docker thật không truy cập được từ sandbox. Đã thêm inspector và báo cáo từng điều kiện, **không nới guard**; regression107 PASS/16 test PowerShell mock, chưa phải verification image thật. Chạy chẩn đoán trước khi retry deploy, xem [DEPLOYMENT_VERIFICATION.md](DEPLOYMENT_VERIFICATION.md). Backup/migration PostgreSQL17.12 riêng và91 tests vẫn PASS lịch sử; backup_complete=true.

## Cách sử dụng

1. Mặc định lịch sử chọn **Đang có hiệu lực**. Nút **Thu hồi** nằm trên mỗi dòng và **Thu hồi Quyết định** trong chi tiết.
2. Hộp thoại yêu cầu lý do không rỗng, tối đa 2.000 ký tự. Chọn **Xác nhận thu hồi** để gửi; **Hủy** hoặc Escape đóng mà không gửi. Nếu đã gửi request, đóng hộp thoại không hủy transaction đang chạy; thông báo sẽ cập nhật theo phản hồi.
3. Quyết định đã thu hồi có nhãn **Đã thu hồi**, hiển thị thời gian/lý do, chỉ đọc các trường OCR và vẫn xem được ảnh gốc. Dùng **Đã thu hồi / Tất cả** để tìm lại.
4. Nút **Khôi phục** có xác nhận riêng. Sau khôi phục, bản ghi lại có thể sửa/Copy/XLSX; lịch sử thu hồi cũ còn nguyên. Chi tiết hiển thị tối đa 100 sự kiện mới nhất, database giữ mọi sự kiện.
5. Upload lại cùng byte ảnh trả bản ghi hiện có với trạng thái thu hồi, không OCR lại hoặc khôi phục. Các thao tác Thu hồi/Khôi phục giữ dữ liệu bản ghi, file và SHA-256.

Copy/XLSX chỉ lấy bản ghi đang có hiệu lực khớp từ khóa, dù bộ lọc hiển thị là Tất cả. Copy toàn bộ giới hạn 1.000 bản ghi; XLSX không giới hạn này. Copy kiểm lại server để loại bản ghi vừa bị client khác thu hồi; không coi cache trình duyệt là nguồn trạng thái chắc chắn. Vẫn đúng 7 cột, không Email; XLSX lưu điện thoại kiểu chuỗi giữ số 0 đầu. Khi dán TSV, cột điện thoại đích trong Excel nên định dạng Text để tránh Excel tự ép kiểu.

## API và trạng thái

- `POST /api/documents/{uuid}/revoke`: JSON `{"reason":"Lý do thu hồi"}`.
- `POST /api/documents/{uuid}/restore`: JSON `{}`.
- Cả hai gửi `Content-Type: application/json`, `X-OCR-Action: confirm`; trình duyệt phải cùng nguồn. Header không phải secret hay quyền truy cập. Không dùng endpoint có side effect bằng GET.
- `GET /api/documents?state=active|revoked|all&q=&limit=200`: mặc định active; `active_count` là số đang có hiệu lực khớp tìm kiếm, `total` là tổng khớp state/tìm kiếm, không phải độ dài trang.
- GET chi tiết và phản hồi PATCH/revoke/restore có `lifecycle_history` mới nhất; list không tải toàn bộ audit của từng dòng.
- `403`: thiếu header xác nhận, Origin khác nguồn hoặc Fetch Metadata báo cross-site. Đây **không phải kiểm thử phân quyền người dùng**.
- `404`: UUID hợp lệ nhưng không có bản ghi. `409`: thu hồi/khôi phục lặp hoặc PATCH bản ghi đã thu hồi. `422`: UUID/body/reason không hợp lệ hoặc gửi thêm danh tính/trường ngoài schema.

Không có xác thực trong prototype: mọi người truy cập được app có thể xem và thao tác; chương trình ngoài trình duyệt có thể tự gửi header. `revoked_by` và `actor_id` luôn NULL, không lấy user/role từ JSON hoặc header tự khai. Lịch sử là append qua API, chưa phải audit có danh tính hoặc chống sửa bởi quản trị DB. Không có cookie authentication nên không thêm CSRF token phiên; Origin/Fetch Metadata/custom header hạn chế request từ website khác, không thay thế auth. Không bật CORS cho website tùy ý. Khi dùng reverse proxy/TLS sau này phải cấu hình Host/scheme/trusted proxy đúng để Origin hợp lệ.

## Schema và migration bảo toàn dữ liệu

- `documents`: thêm nullable `revoked_at TIMESTAMPTZ`, `revoked_reason TEXT`, `revoked_by VARCHAR(250)`; dữ liệu cũ mặc định NULL = đang có hiệu lực. Trạng thái OCR SUCCESS/REVIEW/VERIFIED độc lập.
- `document_lifecycle_events`: UUID, document_id FK RESTRICT, action revoke/restore, reason, actor_id nullable, created_at TIMESTAMPTZ; index theo document_id/created_at. Không có API sửa/xóa sự kiện.
- Thu hồi/khôi phục và PATCH dùng khóa dòng PostgreSQL; sự kiện được ghi trong cùng transaction với metadata. Thu hồi/khôi phục lặp trả 409, không ghi đè timestamp/lý do hoặc thêm event. Sau khôi phục, metadata thu hồi hiện tại được xóa về NULL, lý do cũ vẫn ở event.
- Startup gọi migration version 1 tại `app/schema_migrations.py`, cùng transaction với tạo bảng thiếu, advisory lock để serialize startup, lock_timeout 5 giây. Chỉ ALTER ADD COLUMN và tạo bảng/index còn thiếu; version ở `ocr_schema_migrations`. Chạy lại không nhân đôi version. Đây là runner nhỏ có version, **chưa phải Alembic**; không có downgrade tự xóa cột/bảng.
- Không chạy migration lên database production để kiểm thử. Test thật dùng schema legacy có bản ghi trong PostgreSQL riêng; kiểm cả idempotence và rollback DDL khi tiêm lỗi sau ALTER. Không DROP/TRUNCATE/reset cluster hoặc volumes.
- DDL cần quyền CREATE/ALTER và khóa bảng ngắn; nếu đang có transaction giữ khóa quá lâu, startup thất bại và rollback migration. Không tăng timeout tùy tiện hoặc reset database để xử lý lỗi.

Việc thêm cột nullable dựa trên [PostgreSQL ALTER TABLE](https://www.postgresql.org/docs/17/ddl-alter.html). Giao diện dùng native dialog/showModal, focus Hủy, Escape, label/required và textContent cho lý do; xem [MDN dialog](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog). CLI modern-web-guidance không tải được (EACCES; offline ENOTCACHED); đã đọc SKILL.md, tra cứu nguồn chính thức, không tuyên bố retrieve CLI thành công.

## Cập nhật Docker đang chạy

Dockerfile COPY toàn bộ app/static nên đã bao gồm migration/giao diện mới, không cần đổi ports hoặc volumes. Compose vẫn PostgreSQL 17, DB publish localhost, app publish 0.0.0.0:8001:8000. Không thay firewall hoặc mở Internet.

Trong phiên agent, GET localhost health của deployment hiện tại trả 200, PostgreSQL ok/OCR ready; Docker CLI không có trong PATH và đường dẫn per-user bị giới hạn quyền. Chưa inspect/rebuild/recreate hoặc chứng minh feature mới hoạt động trong container. Suite test riêng chạy PostgreSQL 18.6; không gọi đó là integration PostgreSQL 17/Docker.

PostgreSQL17.12 riêng đã được operator kiểm sau checkpoint ban đầu: restore/migration và91 tests PASS. Lần rollout sau đó dừng ở tag rollback, chưa tới rebuild. Bộ sửa rollback mới được test bằng PowerShell5.1 với mock Docker; không coi đó là đã tạo rollback image thật.

### Rollback image được xác minh trước rebuild

Khi gặp thông báo committed image/configuration could not be verified: dùng **inspect_rollback.ps1** theo [hướng dẫn chẩn đoán](DEPLOYMENT_VERIFICATION.md#chẩn-đoán-verification-thực-tế-chưa-có-root-cause-được-chứng-minh). Helper mới ghi rollback-verification.private.json với từng predicate trước throw; không log values ENV hoặc tự bỏ qua mismatch. Chưa được coi helper đã sửa đúng nguyên nhân Docker thực tế khi chưa có report.

`scripts/deploy_revocation.ps1` dùng helper `scripts/rollback_image.ps1`:

1. Inspect **container** bằng ID đầy đủ: xác nhận vẫn Running/không Paused, lấy recorded Image ID và reference gốc Config.Image. Reference có thể trỏ sang image khác sau retag/build; không coi tên giống nhau là đủ.
2. Inspect từng **image** trong store hiện tại theo ID rồi reference. Chỉ tag khi image.Id trùng recorded Image ID của container và Cmd/Entrypoint/WorkingDir/User/ports/volumes/healthcheck/stop signal phù hợp. Inspect lại tag đích để xác minh đúng ID/config. Không ghi đè tag rollback đã tồn tại.
3. Khi image không truy xuất/tag được hoặc không chứng minh được đúng image, inspect lại chính container app rồi `docker commit` nó thành tag local mới, thêm label nguồn. Không export/import. Docker commit mặc định pause app ngắn để snapshot nhất quán; không stop/remove container và không động vào PostgreSQL.
4. Commit phải trả Image ID hợp lệ; image inspect tag phải khớp ID/label nguồn/config khởi động và toàn bộ Env trong bộ nhớ. Nếu commit/inspect/config không đạt, dừng trước `compose up`, không xóa image/container/volume để thử lại.
5. Lưu tag, Image ID thực tế, method tag/commit, container nguồn và metadata startup trong `.cache/rollout-TIMESTAMP-UUID/rollback-image.private.json`, kèm before.json. Không lưu Env values hoặc raw inspect vào log; ACL thư mục chỉ người vận hành, SYSTEM và Administrators. Đối chiếu Compose app ID chưa đổi trước rebuild.

Image từ commit **có thể chứa credentials trong ENV hoặc file ở writable layer**; chỉ giữ trong Docker store local với quyền daemon được IT quản lý, không push lên registry hoặc chia sẻ/save archive không bảo vệ. ACL metadata không kiểm soát quyền đọc image của người có quyền Docker. Commit **không chứa dữ liệu mounted storage/DB**, không thay thế backup cả hai phần. Xem [Docker commit](https://docs.docker.com/reference/cli/docker/container/commit/) và [các image store riêng của Docker Desktop](https://docs.docker.com/desktop/features/containerd/).

Người vận hành có Docker CLI, sau khi backup **DB cùng storage/images** theo [runbook](LAN_DEPLOYMENT.md#backup-và-khôi-phục), kiểm đúng project/volume/storage và duyệt cửa sổ bảo trì:

```powershell
Set-Location D:\OCR_Quyet_Dinh
docker compose config -q
docker compose ps
# Giữ guard rollback; không chạy compose up trực tiếp để bỏ qua xác minh image.
# L?nh ?? ch?y SUCCESS; kh?ng t?i d?ng READY sau khi app ?? ??i.
powershell.exe -NoProfile -NonInteractive -File .\scripts\complete_revocation.ps1 -Readiness .cache\deployment-readiness-20261118-143036-53396af1.json
if ($LASTEXITCODE -ne 0) { throw 'Ch?a ??t nghi?m thu; ??c deployment-result, kh?ng reset DB.' }
Invoke-RestMethod http://127.0.0.1:8001/api/health
```

Lệnh up rebuild/recreate **app**, không DB; startup app sẽ nâng schema cộng thêm trong DB được cấu hình. Cần backup trước bước này. Không dump toàn bộ docker inspect/config/environment lên báo cáo vì có credentials. Kiểm logs riêng tư nếu startup lỗi, không chia sẻ raw OCR/credentials.

Sau cập nhật, reload trình duyệt, xác nhận bộ lọc/nút mới và endpoint mới có trong OpenAPI. Dùng dữ liệu giả lập trên môi trường test để chạy một vòng thu hồi/khôi phục và đối chiếu ảnh/hash/event; không thu hồi thử hồ sơ thật. Các bản ghi cũ phải còn nguyên, hiệu lực active vì metadata mới NULL. Chưa làm rollout hoặc restore drill trong phiên này. Không rollback về app cũ không biết lọc revoked sau khi đã có thu hồi; cần bản tương thích hoặc kế hoạch xử lý rõ ràng. Không rollback schema bằng xóa cột/bảng lịch sử.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe scripts/verify_system.py
# Browser dùng dependency Playwright dev và Edge/Chrome đã cài:
$env:BROWSER_CHANNEL='msedge'
npm.cmd run test:frontend
$env:BROWSER_CHANNEL='chrome'
npm.cmd run test:frontend
```

Ở máy agent, Playwright dùng NODE_PATH bundled đã ghi trong handoff; không thêm đường dẫn máy agent vào dependency production. Chạy browser tuần tự vì có Ctrl+V dùng clipboard thật. API trong browser suite được mock; PostgreSQL/OCR/migration thật được kiểm bằng pytest trên cluster riêng, không gọi browser mock là end-to-end Docker.

Kết quả thực tế và artifact riêng tư nằm trong [SYSTEM_VERIFICATION.md](SYSTEM_VERIFICATION.md) và [SESSION_HANDOFF.md](SESSION_HANDOFF.md). Không chạy integration bằng URL DB production hoặc copy credentials/ảnh/nhân sự vào tài liệu/log Git.
