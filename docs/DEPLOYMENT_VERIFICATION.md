# Triển khai Thu hồi/Khôi phục — kiểm tra ngày 2026-11-18

**Ki?m ch?ng ??c l?p cu?i: SUCCESS.** Report .cache/deployment-result-20261118-143052-39a55b58.json; app577377e45827/image443d5f588bf6,4 source hashes kh?p, DB17.12 Healthy/container/volume kh?ng ??i. Migration1, API/Edge LAN/fake lifecycle/TSV/XLSX7 c?t/no Email/revoked excluded PASS.17 h? s?/18 file c? kh?p fingerprint/hash; gi?1 fake revoked/?nh. Full141 PASS tr?n PG17 ri?ng. Check ??c l?p .cache/deployment-check-after-3e74d6ade8ec4fafb5d7def508d1ca12.json. Root cause/recovery ? [ROLLBACK_READINESS.md](ROLLBACK_READINESS.md). READY ?? d?ng kh?ng t?i s? d?ng; kh?ng rollback old-image sau lifecycle events.


### Deployment SUCCESS — 2026-11-18 14:31 +0700

- Bằng chứng operator: `.cache/deployment-result-20261118-143052-39a55b58.json`. App container `577377e45827`, image `sha256:443d5f588bf62dc12a1d6f95118fe49edaa125e637d3f8f82f6d0600d8762062`; PostgreSQL Healthy, container/volume DB giữ nguyên.
- Backup đã kiểm chứng; 17 bản ghi và 18 file cũ được đối chiếu bảo toàn. Không sửa hồ sơ nhân sự để thử nghiệm.
- OpenAPI revoke/restore, API thật và giao diện LAN trên browser máy chủ đã PASS; hộp thoại/lý do bắt buộc, thu hồi/khôi phục dữ liệu giả lập, Excel7 cột/loại revoked, ảnh/OCR giữ nguyên; không có runtime ERROR/CRITICAL/Traceback trong cửa sổ rollout. Chưa coi đây là kiểm thử từ máy khác/VLAN khác.
- Giữ thêm đúng1 bản ghi/ảnh giả lập để kiểm toán, kết thúc ở trạng thái đã thu hồi. Không xóa vật lý DB/volume/ảnh; prototype chưa có auth/HTTPS, không Internet.
- Rollback image ID `sha256:0c895599b5170edbbe580790c7b6d5cc9aa6240ff6ba6a573e236af105020459`. Không dùng image cũ không biết lọc revoked sau khi đã có audit thu hồi; không downgrade/xóa schema.

Các phần bên dưới là lịch sử trước nghiệm thu.

### Trạng thái mới nhất — đã sửa CPU hang, chưa cho phép deployment

Debug chỉ đọc trên Docker thật xác định lỗi Get-Content ETS metadata khi serialize original_stage_exit_codes. Sau File.ReadAllLines và supervisor timeout, standalone PowerShell5.1 diagnostic PASS4344ms. Đây **không phải rollback/deployment PASS**: User container=""/image=null còn khác, report rollback_verified=false. Chi tiết/lệnh/test29 PASS ở [POWERSHELL_DIAGNOSTICS.md](POWERSHELL_DIAGNOSTICS.md).

**Backup cũ đã stale:** live17 documents/18 files; backup16/17. Fingerprint16 bản ghi và hash17 file cũ được xác nhận giữ nguyên, có thêm1 record/file. Pre-deploy freshness FAIL an toàn; không tạo backup mới hoặc migration/deploy trong nhiệm vụ debug. Lần deploy tiếp theo phải kiểm chứng backup mới và rollback đầy đủ. App vẫn Running/PG Healthy, health200/OpenAPI chưa revoke/restore.

Các mục dưới đây là lịch sử; không chạy chuỗi deploy cũ chỉ vì diagnostic PASS.

### Cập nhật mới nhất — chuỗi operator một lệnh, chưa nghiệm thu SUCCESS

Đã thấy report `.cache/deployment-result-20261118-105320-a5cc200e.json` ở trạng thái IN_PROGRESS; chưa có diagnostic/kết quả cuối. HTTP health máy chủ qua localhost và IP LAN200 nhưng OpenAPI vẫn cũ tại lần kiểm mới nhất. Không chạy hai rollout đồng thời. Hỏi trạng thái terminal trước khi retry; không kết luận nguyên nhân Docker từ báo cáo chưa hoàn tất.

Khi lần trước đã kết thúc, chạy ngoài Codex:

```powershell
Set-Location D:\OCR_Quyet_Dinh
powershell -NoProfile -File .\scripts\complete_revocation.ps1 -Backup .cache\deployment-backup-20261118T020510Z-bdd9d1cd
```

Chuỗi dừng nếu diagnostic/backup/rollback/migration không đạt; kiểm dữ liệu mới và tạo backup mới rồi restore PostgreSQL17 riêng nếu backup cũ lệch; rebuild riêng app bằng --no-deps. Nghiệm thu thật tạo đúng1 bản ghi giả lập mới, kiểm API và Edge qua LAN URL, thu hồi/khôi phục/required reason/filter/Excel7 cột/ảnh/OCR, giữ bản ghi giả lập đã thu hồi để kiểm toán. Không sửa hồ sơ thật. Nếu lỗi, rollback app chỉ khi dữ liệu cũ khớp và chưa có lifecycle activity; không tự restore DB/downgrade/xóa volumes.

Report deployment-result-* chứa stage, kết quả guard và acceptance không có secrets; log chi tiết ở thư mục complete-deploy-* có ACL hạn chế. Bản script mới lưu stage/timestamp mỗi bước (lần đang chạy từ bản trước có thể vẫn hiện initialize cho tới khi kết thúc). record_deployment.py chỉ viết checkpoint SUCCESS khi toàn bộ bằng chứng đạt. Browser LAN trên máy chủ không thay thế kiểm thử từ máy/VLAN khác.

Rollback JSON canonical/probe không chạy được bổ sung, **18 PowerShell5.1/mock tests PASS**; chưa có metadata Docker thật để khẳng định root cause hoặc rollback actual PASS. Các mục dưới là lịch sử trước chuỗi operator này.

**Trạng thái mới nhất: commit đã được operator thực hiện nhưng verification vẫn thất bại; web chưa được cập nhật.** Chưa đọc được metadata thật do Docker/ACL sandbox, không kết luận root cause hoặc nới guard. Backup/restore/migration PostgreSQL17.12 đã PASS; lượt debug này không chạy deployment/commit container thật.

### Chẩn đoán verification thực tế: chưa có root cause được chứng minh

Rollout lỗi mới nhất: `.cache/rollout-20261118-094132-ce4f53d2/`; sandbox không đọc được vì ACL. Log helper cũ chỉ lưu exit code, commit stdout ID không được giữ. Không được suy ra Cmd/Env/ID/label sai chỉ từ thông báo gộp dòng118. Có4 nhóm điều kiện:

| Điều kiện | Bằng chứng cần đọc |
|---|---|
| image inspect được | Exit code/JSON/Id/Os hợp lệ trong image store hiện tại; chưa biết nếu không có dữ liệu |
| Id khớp commit output | So ID trả về bởi commit với image inspect tag; không nhầm với recorded Image ID của container cũ |
| Label nguồn khớp | ocr.rollback.source-container phải khớp container ID đã snapshot |
| Startup/Env khớp | Cmd/Entrypoint/WorkingDir/User/ExposedPorts/Volumes/StopSignal/Healthcheck và Env; cần phân biệt khác giá trị với khác biểu diễn JSON, không tự bỏ qua |

Chạy **chỉ inspect**, ngoài Codex:

```powershell
Set-Location D:\OCR_Quyet_Dinh
.\scripts\inspect_rollback.ps1 -RolloutDirectory .cache\rollout-20261118-094132-ce4f53d2
```

Report .cache/rollback-diagnostic-TIMESTAMP-UUID.json an toàn để đọc: Engine/context/store, container/Image IDs/reference/tag, label-match, boolean và shapes/count/keys của từng trường, Env equality/count; không có Env/Cmd values/raw Config. Mặc định không commit hoặc compose up. Đã yêu cầu operator chạy và chưa nhận được report thực tế trong lượt này.

Nếu report cũ không có commit stdout và các thuộc tính còn lại đều đúng, có thể explicit `-CreateSnapshot` để tạo local app rollback độc lập và ghi cả returned ID; tùy chọn này pause app ngắn theo mặc định commit, giữ snapshot, không rebuild/restart hay sửa DB. Không dùng để né mismatch. Helper New-VerifiedRollbackImage bây giờ ghi rollback-verification.private.json trước throw với từng predicate và ID/tag, vẫn giữ nguyên yêu cầu xác minh.

Tests cuối debug: **107 PASS/0 FAIL/ERROR/SKIP** trên PostgreSQL18.6 riêng; gồm16 rollback tests PowerShell5.1/mock Docker. Artifact .cache/system-verification-7bfe1b2ee39949a991a682e201f55270/, port63345/server đã dừng. Baseline103 trước instrument PASS.4 ca mới: inspector chỉ đọc/redaction khi Cmd hoặc Env sai, sai source label, sai commit/Image ID; kiểm mọi nhánh lỗi không rebuild. Không tuyên bố Docker actual verification hoặc web rollout PASS.17 file storage giữ hash backup; database production/app source không thay đổi.

Sau khi có report, sửa đúng predicate/representation nếu chứng minh được sai, thêm fixture theo metadata thật đã loại secrets, kiểm lại image thật độc lập; chỉ sau PASS mới chạy lại deploy_revocation.ps1. Chưa nên retry production chỉ để thu lại cùng thông báo chung.

### Sửa lỗi No such image khi giữ rollback

- Script cũ gọi docker image tag trực tiếp với container.Image. Lỗi người dùng cung cấp xác nhận digest đó không truy xuất/tag được trong image store hiện tại; container vẫn phục vụ bởi runtime/rootfs không chứng minh image store còn bản ghi tag được.
- Container.Config.Image là reference lúc tạo, có thể đã đổi đích; container.Image là recorded ID; docker image inspect mới kiểm image hiện có trong store. Chưa đủ dữ liệu để kết luận đã xóa image, đổi store/context hoặc khác biệt digest/manifest. Không tự đổi store/cleanup Docker để sửa lỗi. Docker Desktop có các store classic/containerd riêng; xem [Docker docs](https://docs.docker.com/desktop/features/containerd/).
- scripts/rollback_image.ps1 inspect typed container/image, chỉ tag candidate có Id và startup config phù hợp, verify tag. Không chứng minh/tag được thì commit đúng container sau recheck; inspect ID/label/Cmd/Entrypoint/Env trước ghi metadata. Không export/import, push, remove hoặc bỏ qua rollback.
- Metadata tag/ID/method/provenance/startup ở thư mục rollout có ACL hạn chế, không ghi Env values/raw inspect/log; commit có thể chứa Env secrets nên chỉ lưu local và giữ quyền daemon hạn chế. Mounted storage/DB không được commit, backup riêng vẫn bắt buộc.
- **12/12 test PASS trên Windows PowerShell5.1.26100.9818**, mock Docker, chạy đoạn gate/metadata/build lấy từ script operator thật. Gồm tag trực tiếp/reference, missing/moved image, tag fail/mismatch rồi commit, commit fail/uninspectable/wrong command/wrong Env, source container stopped, tag đã tồn tại. Mọi nhánh không hợp lệ không gọi compose up hoặc ghi before.json; test khẳng định không lộ fake secret.
- Full runner sau sửa: **103 PASS/0 FAIL/0 ERROR/0 SKIP**, PostgreSQL18.6 riêng, artifact `.cache/system-verification-2eb0353a23694d30be894e9b392d47d7/`, server port59207 đã dừng. Đây gồm12 test mới; PostgreSQL17 baseline91 PASS vẫn là kết quả thật trước sửa helper. Không gọi103 là test Docker/commit thực tế.
- PowerShell helper/deploy parse PASS; thử ACL trên thư mục test mới cho3 rules/current user+SYSTEM+Administrators, inheritance protected. Health app hiện tại200,17 file storage hash nguyên vẹn. Không chạy deployment/commit thật hoặc sửa production DB trong nhiệm vụ sửa script.

### PostgreSQL17 và điều kiện triển khai đã đạt

- Artifact thực tế: `.cache/system-verification-7b2589e3d9024a92a69940838bdaae7d/`, đúng image PostgreSQL17.12 của DB hiện tại. Restore/migration/idempotence và 16 ảnh PASS, JUnit **91 PASS/0 FAIL/0 ERROR/0 SKIP**; container test đã dừng, volume giữ lại, production_writes=false.
- manifest hiện **backup_complete=true**, restore_postgresql17.passed=true/migration_passed=true. Fingerprint live16 bản ghi vẫn khớp backup; hash archive/17 file ảnh giữ nguyên. Pre-check thật PASS tại `.cache/deployment-check-before-87a1208000c64002bddfd4c03502142b.json`.
- Đã tạo `scripts/check_deployment.py` (chỉ đọc; before/after), `scripts/deploy_revocation.ps1` (operator), `scripts/check_lan_frontend.cjs` (browser read-only; chặn mọi request ghi). Python compile/PowerShell parse/Node syntax đạt. Phần thực thi Docker rollout chưa được chạy trong sandbox.
- Người vận hành chạy `scripts/deploy_revocation.ps1 -Backup .cache/deployment-backup-20261118T020510Z-bdd9d1cd` ngoài Codex: kiểm lại backup, inspect đúng container/mounts/DB localhost, giữ tag image cũ, rebuild **riêng app**, rồi kiểm health/API/filter/XLSX/fingerprint và DB container/volume không đổi. Metadata riêng tư ở .cache/rollout-TIMESTAMP/before.json; không in environment credentials.
- Chưa có kết quả sau rollout; không đánh dấu migration live/API mới/LAN UI PASS trước khi quan sát thực tế. Không thu hồi thử hồ sơ thật.

## Bằng chứng hiện tại

| Hạng mục | Kết quả thực tế |
|---|---|
| App hiện tại | GET localhost:8001/api/health HTTP 200, PostgreSQL ok/OCR ready. Bản cũ, OpenAPI chưa có revoke (đã kiểm ở checkpoint source trước). |
| Engine/container | Docker Desktop/backend có process; CLI không trong PATH, thư mục per-user Access denied; hai pipe dockerDesktopLinuxEngine và docker_engine trả PermissionError. Chưa inspect version Engine/container IDs/Health runtime. |
| PostgreSQL thực tế | SQL chỉ đọc xác nhận **17.12**, Debian 17.12-1.pgdg13+1, x86_64 Linux; database khớp cấu hình host localhost:5433, server port 5432. Không suy phiên bản từ tag postgres:17. |
| Schema/bản ghi cũ | Public chỉ có documents, **16 bản ghi**, chưa có revoked_at. Fingerprint toàn bộ giá trị các cột cũ trước/sau backup không đổi. Không thu hồi/khôi phục/PATCH/upload thử hồ sơ thật. |
| DB dump | **Tạo được** custom archive bằng pg_dump host **18.6**, 13.878 byte, SHA-256 đã kiểm, pg_restore --list đọc được. Dump dùng snapshot được export từ transaction REPEATABLE READ READ ONLY, fingerprint lấy cùng snapshot. |
| Storage backup | **PASS**: 17 file gồm placeholder, 11.224.457 byte; hash bản sao khớp host. Cả 16 ảnh DB tham chiếu khớp SHA-256 với host, backup và ảnh đang phục vụ qua API. |
| Restore native | **FAIL** trên PostgreSQL 18.6 riêng: `unrecognized parameter "pg_attver"` trong DDL archive. Không sửa/strip tùy chọn để ép test PASS. Restore single-transaction đã rollback; server riêng đã dừng (pg_ctl status exit 3), dữ liệu test giữ lại. |
| Restore/migration PostgreSQL 17 | **PASS thực tế sau bước operator:** PostgreSQL17.12 riêng, restore16 bản ghi/ảnh khớp, migration/idempotence và pytest91/91. Lỗi native18.6 không còn là blocker backup sau khi restore17 đã đạt. |
| Regression source | **91 pytest PASS, 0 FAIL/ERROR/SKIP**, PostgreSQL 18.6 riêng, port 59963; runner server đã dừng, không xóa DB. Chỉ thay test harness để hiểu cổng host/container khác nhau. |
| Frontend/LAN tính năng mới | **CHƯA KIỂM TRÊN DEPLOYMENT**. Edge/Chrome 26/26 API mock là kết quả giai đoạn source trước, không chạy lại hoặc gọi là test LAN/production. |

pg_dump có thể đọc server cũ hơn, nhưng khả năng restore phải kiểm thực tế; xem [PostgreSQL pg_dump](https://www.postgresql.org/docs/18/app-pgdump.html). Log hiện tại chỉ chứng minh archive chứa pg_attver mà server native 18.6 không nhận, chưa đủ kết luận mọi PostgreSQL 17/18 đều không tương thích.

## Nơi lưu backup và mức xác minh

Trong workspace host, **bị Git ignore và Docker build ignore**, không nằm trong static/storage được app phục vụ:

```text
.cache/deployment-backup-20261118T020510Z-bdd9d1cd/
  database.dump
  storage/
  manifest.json
  storage-manifest.private.json
  archive-toc.private.txt
  restore-native/  (cluster thử restore, đã dừng; không xóa)
```

Ban đầu manifest ghi backup_complete=false vì native_restore FAIL. Sau khi operator chạy verifier và agent đọc summary/JUnit, **backup_complete=true**, restore_postgresql17.passed=true; native_restore.passed=false vẫn giữ để lưu lịch sử. Không suy ra restore chỉ từ file/hash/TOC; trạng thái mới dựa trên restore17 thật và fingerprint dữ liệu.

Backup chứa dữ liệu nhân sự, chỉ lưu riêng tư, không commit/upload/chia sẻ log/archive. Đây là bản sao rollback trên cùng ổ D:, chưa phải backup off-host chống mất máy/ổ đĩa. Không copy .env/credentials vào backup. Mật khẩu kết nối chỉ dùng trong môi trường process; tài liệu/log Git không có giá trị secrets. .dockerignore mới loại .cache, .env, storage, Data và môi trường dev khỏi build context.

## Bước cần terminal bên ngoài Codex

Do CLI/named pipe bị sandbox từ chối, chạy bước **chỉ kiểm chứng riêng** dưới đây tại PowerShell có Docker CLI hoạt động:

```powershell
Set-Location D:\OCR_Quyet_Dinh
.\.venv\Scripts\python.exe scripts/verify_postgres17_backup.py --backup .cache/deployment-backup-20261118T020510Z-bdd9d1cd
```

Script chưa chạy được trong sandbox; py_compile đạt, preflight dừng đúng trước mọi thao tác khi không có CLI. Nó sẽ:

1. Lấy đúng image ID từ service db hiện tại; không pull tag mới, không đọc/in environment credentials container.
2. Tạo container/volume mới tên ocr-pg17-verify-UUID/ocr_pg17_verify_UUID, chỉ publish localhost/cổng ngẫu nhiên. Không chạm volume production.
3. Xác nhận server thực PostgreSQL 17, restore archive vào DB mới; so fingerprint 16 bản ghi và SHA ảnh backup.
4. Chạy migration hai lần trên bản sao và xác nhận dữ liệu cũ không đổi, chưa có bản ghi bị thu hồi.
5. Chạy full pytest trên DB rỗng thứ hai trong cùng container test, dùng ảnh giả lập; không test bằng DB restore chứa dữ liệu nhân sự. Harness nhận OCR_TEST_SERVER_PORT=5432 và URL localhost/cổng map riêng.
6. Dừng đúng container test, giữ volume/data; lưu summary/pytest.xml/log private dưới .cache/system-verification-UUID. Chỉ đánh dấu backup_complete/restore_postgresql17 thành công khi các kiểm tra thật đạt. Không build/stop/update app production.

Nếu restore vẫn lỗi, dùng pg_dump/pg_restore từ chính image 17.12 để tạo archive mới, hoặc bộ client/server patch tương thích do IT quản lý; phải thử lại trên DB mới riêng. Không tự cập nhật PostgreSQL production, sửa system catalog/loại pg_attver khỏi archive, bỏ lỗi hoặc restore đè để vượt kiểm tra.

## Điều kiện tiếp tục rollout

- Có restore và migration PostgreSQL 17 riêng PASS cùng source hiện tại; pytest không fail/skip; backup fingerprint/hash ảnh còn phù hợp. Nếu có ghi mới từ LAN trong lúc chờ, tạo backup mới nhất quán và kiểm lại trước bảo trì.
- CLI inspect xác định đúng app/db, project name, app bind D:\OCR_Quyet_Dinh\storage và volume DB thực tế; DB không mở ra LAN. Ghi image ID cũ và giữ tag rollback trước build. Không giả định tên volume từ file Compose.
- Backup hợp lệ, cửa sổ bảo trì, giữ nguyên project/volume. Theo [REVOCATION.md](REVOCATION.md), chỉ `docker compose up -d --build --no-deps app`; startup tự chạy migration cộng thêm. Không down -v, prune/reset Docker hoặc recreate DB.
- Sau đó kiểm health, OpenAPI revoke/restore, frontend/filter, XLSX 7 cột/active, row fingerprint cũ và hash ảnh. Chỉ dùng UUID không tồn tại cho negative API smoke ở live; không thu hồi thử hồ sơ thật. Test happy path thực hiện trên DB test; chỉ tạo bản ghi giả live nếu được cho phép cụ thể.
- Kiểm URL LAN qua browser và máy khác trong phạm vi được duyệt; chưa tuyên bố toàn công ty truy cập được. Prototype vẫn chưa auth/HTTPS, actor NULL, không Internet.

## Rollback

Hiện chưa thay deployment/schema nên **không cần rollback production**; giữ app/DB hiện hữu hoạt động. Backup native chưa restore đạt, không dùng làm lệnh phục hồi tự động.

Khi có rollout thực tế: nếu startup migration lỗi, transaction DDL rollback; kiểm schema thực tế trước đổi app image. Chỉ quay lại image cũ đã ghi nếu chưa có event thu hồi và schema tương thích được xác nhận. App cũ không lọc revoked nên **không dùng để phục vụ sau khi đã thu hồi bản ghi**. Nếu migration đã commit hoặc có dữ liệu mới, giữ schema/audit, dùng image tương thích/sửa tiến; không xóa cột/bảng lịch sử. Phục hồi database từ archive chỉ theo kế hoạch được duyệt, ưu tiên DB/volume mới và bản sao storage, đối soát dữ liệu phát sinh; không restore đè production hoặc reset volumes trong script này.

Artifact regression mới: .cache/system-verification-352aa0d28fe848d9a8bd45c6653a6970/. Script backup đọc nguồn hiện tại nhưng không migrate/update; mọi restore ghi vào cluster/container test mới.
