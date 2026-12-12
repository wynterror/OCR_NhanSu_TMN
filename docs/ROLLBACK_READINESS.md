# Rollback và backup trước triển khai — 2026-11-18

**K?t qu? cu?i: deployment SUCCESS l?c14:31 Asia/Saigon.** Report .cache/deployment-result-20261118-143052-39a55b58.json. App m?i/PG17.12 Healthy,141 tests PASS, real API/Edge LAN/TSV/XLSX acceptance PASS,17 h? s?/18 file c? gi? nguy?n. Hi?n18 records=17active+1fake revoked,19 file,5 events actor NULL ch? fake. Ki?m ??c l?p sau deploy PASS;4 source hashes trong container kh?p workspace. C?c l?n FAILED b?n d??i gi? l?m l?ch s?.

**B? sung root cause Compose namespace:** probe t?ng k? th?a project/service production t? image commit, l?m Compose nh?n nh?m app replicas v? conflict t?n. ?? override sang private namespace cho m?i probe, READY gate ki?m scope production ??ng1 app; cleanup guard kh?ng -v/-f, audit th?c removed0 v? Compose ?? d?n probe c?. Snapshot cu?i rollback-ready-final-20261118.json/runtime-final, image73068bcf09915868e0f5a86b7168b9f396c90e9dd6f39805a57d3d181b04a888; deployment snapshot cu?i0c895599b5170edbbe580790c7b6d5cc9aa6240ff6ba6a573e236af105020459. Ch? local, kh?ng push/export. READY143036 ?? d?ng; c?n baseline/rollback t??ng th?ch ? l?n ph?t h?nh sau khi c? revoked/events, kh?ng x?a events ?? v??t guard.


Đây là bằng chứng từ Docker thật, không suy ra readiness từ unit tests. Kết quả deployment cuối phải xem checkpoint đầu [SESSION_HANDOFF.md](SESSION_HANDOFF.md) và deployment-result mới nhất; READY không đồng nghĩa SUCCESS.

## Root cause và sửa guard port/mount

- Docker Engine29.9.2, Docker Desktop. Image commit giữ các label `desktop.docker.io/binds/0/*`, `desktop.docker.io/ports.scheme=v2`, `desktop.docker.io/ports/8000/tcp=0.0.0.0:8001` và label Compose của container nguồn. Chúng là metadata host cụ thể, không phải ExposedPorts nội bộ.
- Probe A/B **chưa start** chứng minh giữ label bind cũ khiến source mount trở về `D:/OCR_Quyet_Dinh/storage` mặc dù CLI yêu cầu backup. Override chỉ metadata Desktop trên PRIVATE probe cho source đúng backup; image production không bị sửa. `.cache/desktop-labels-ab-proof.json` và desktop-labels-variants-proof.json giữ bằng chứng đã loại ENV.
- Không dùng port-label rỗng: Engine tạo request HostIp/HostPort rỗng, có thể là yêu cầu cấp cổng động. Trên Engine đã đo, giá trị v2 `[]` cho private probe tạo zero binding trước start. Bind metadata được override rỗng để dùng mount CLI rõ ràng; nhãn provenance/source container vẫn giữ.
- Canary chỉ chạy sleep, không có mount/DB/app command: lúc running, HostConfig có placeholder `""/""` nhưng NetworkSettings.Ports={8000/tcp:[]} và không host endpoint. `.cache/desktop-runtime-ports-proof.json`. Vì vậy runtime guard cũ dựa vào truthiness HostConfig map đã báo sai; internal EXPOSE8000 không phải publish8001.
- Guard mới **không bỏ kiểm tra**: trước start yêu cầu zero PortBindings, đúng backup read-only, URL DB private, rootfs read-only; sau start yêu cầu network internal thật, không explicit host request, không actual endpoint và `docker port` rỗng. Cổng cụ thể8001/5433, cổng động đã cấp, mount production hoặc DB production đều bị chặn. Quy tắc placeholder chỉ dùng cùng toàn bộ bằng chứng runtime/internal network, không tự normalize null/empty hoặc cho qua binding có địa chỉ/cổng.
- Portable Config/host-specific HostConfig khác nhau theo [Moby Config](https://github.com/moby/moby/blob/master/api/types/container/config.go); nguyên nhân label cụ thể ở trên được chứng minh bằng thử nghiệm Engine tại đây, không coi là quy luật mọi Docker version.

## UID/GID và image provenance

Giữ strict Container.Config.User="" so với Image.Config.User=null. Helper chỉ PASS khi daemon tạo effective-config probe và xác nhận image ID/commit returned ID/tag/source label/startup/ENV. Probe không start. Kiểm thêm source PID1 và hai probe Python cố định: UID0/GID0/groups[0] cùng nhau, không đọc/in ENV. Không tuyên bố hai User luôn tương đương.

Snapshot đầu: `.cache/rollback-ready-20261118.json`, runtime proof `.cache/rollback-runtime-20261118.json`. Sau lần rollback an toàn do lỗi PS stderr, source container đổi nên đã tạo snapshot/proof mới ở rollback-ready-retry-20261118.json và rollback-runtime-retry-20261118.json, không dùng lại readiness có source ID cũ. Image/snapshot chỉ local; commit có thể chứa ENV secrets, không push/export/chia sẻ. Private metadata có ACL người vận hành/SYSTEM/Administrators.

## Backup mới

Đường dẫn đúng: **.cache/deployment-backup-20261118T043724Z-02678a7c/**. Không dùng backup16/17 cũ cho lần triển khai này.

- 17 documents,18 file storage (17 ảnh được DB tham chiếu và placeholder); tổng11.583.826 byte. DB dump14.286 byte.
- Archive SHA-256: `83c1b37c404b50a0b8096605858fb74ec559756101f62f3ff72559ee9e64663e`.
- pg_dump dùng exported REPEATABLE READ READ ONLY snapshot; DB fingerprint và từng file hash trong manifest. Đối chiếu host/backup/API ảnh thật bằng hash, không in nội dung nhân sự.
- Restore vào PostgreSQL17.12 riêng, migration hai lần/idempotence, fingerprint17 bản ghi và ảnh vẫn khớp. Rollback app boot trên DB copy đó và storage backup read-only; private internal network, không publish cổng app; GET health/history/17 ảnh PASS. Container app/test DB dừng, volume/network/test data giữ, không xóa production.
- Full tests đã đạt139 PASS/0 FAIL/ERROR/SKIP trước sửa native invocation cuối; xem manifest.restore_postgresql17.private_report cho lượt cuối mới hơn, không suy kết quả từ số đếm cũ. Các lần test private guard FAIL vẫn giữ summary để kiểm toán; không sửa thành PASS.

## Sự cố PowerShell khi deploy và cách xử lý

Lần .cache/deployment-result-20261118-141048-feae5205.json FAILED vì PS5.1 coi progress stderr của Compose là RemoteException dưới ErrorActionPreference=Stop; chưa đến synthetic acceptance. Guard dữ liệu cho phép rollback về app cũ, app vẫn Running/DB Healthy17 hồ sơ, schema chưa migrate. Không gọi là mất dữ liệu hoặc Docker build exit failure khi chưa có exit code thật.

Thêm Invoke-LoggedNativeCommand: local ErrorActionPreference=Continue, stderr/progress giữ ở private log, kiểm **exit code thực**, khôi phục preference sau gọi. Dùng cho build/rollback, Python/Node và runtime logs; lỗi exit!=0 vẫn dừng. Tests thực PS5.1/native Python kiểm progress stderr exit0 và exit7. Ban đầu fixture -c lỗi quoting Windows; đã đổi sang file Python để đo exit code đúng, không đổi expected để bỏ lỗi.

## Gate và lệnh operator

- Enter/Exit-RevocationOperation giữ FileShare.None cross-process/session, hỗ trợ nested complete->deploy cùng thread. Tests kiểm exclusion và release sau process exit; kiểm legacy deployment process khi ghi READY.
- check_readiness.py so lại image/tag/probe/source app ID, ENV/startup trong RAM, backup/hash/fingerprint, private boot/PG17/JUnit và hash app/static/Dockerfile/Compose/requirements. READY cũ bị chặn nếu app/image/dữ liệu/source đổi.
- complete_revocation.ps1/deploy_revocation.ps1 yêu cầu READY evidence, giữ lock, kiểm lại freshness sau snapshot trước rebuild. Chỉ update app --no-deps; không recreate DB hoặc đổi volume/storage. Không tự tạo backup mới trong lúc deploy khi readiness stale.

Lệnh một lần, **chỉ dùng readiness mới nhất còn hợp lệ** (không chạy song song hoặc dùng lại report sau app đã đổi):

```powershell
Set-Location D:\OCR_Quyet_Dinh
$ready = '.cache\deployment-readiness-TIMESTAMP-UUID.json' # Thay bằng report READY thực tế vừa kiểm chứng
& powershell.exe -NoProfile -NonInteractive -File .\scripts\complete_revocation.ps1 -Readiness $ready
if ($LASTEXITCODE -ne 0) { throw 'Deployment chưa đạt nghiệm thu; giữ DB/volumes/ảnh và đọc deployment-result mới nhất.' }
```

Chuỗi nghiệm thu image/container mới, DB Healthy/không đổi, OpenAPI revoke/restore, API OCR/upload/edit/soft-revoke/restore thật trên **một bản ghi giả lập mới**, Edge qua LAN URL, modal/lý do/filter/read-only, TSV/XLSX7 cột/giữ0 đầu/loại revoked, fingerprint dữ liệu cũ và runtime errors. TSV payload được kiểm trong RAM tại boundary clipboard; không ghi clipboard OS hoặc log thông tin nhân sự. Giữ bản ghi giả lập kết thúc revoked, ảnh/OCR/audit nguyên vẹn; không cleanup bằng delete.

## Rollback khi nghiệm thu lỗi

- Nếu chưa có thay đổi dữ liệu/lifecycle: can_rollback_app.py phải PASS, image ID/tag đã xác minh; chuỗi dùng Compose override riêng app, --no-deps --no-build --pull never. DB/schema/ảnh giữ nguyên, không restore dump lên production tự động.
- Nếu có lifecycle events, fake test hoặc dữ liệu mới làm fingerprint khác: **không trả về image cũ không biết lọc revoked**. Giữ app/dữ liệu hiện tại, báo FAILED và xử lý bản sửa tương thích; cô lập truy cập nếu cần theo chính sách IT. Không xóa event/fake/ảnh hoặc downgrade schema để ép rollback.
- Chỉ ghi deployment SUCCESS khi mọi acceptance thật đạt; browser LAN trên máy chủ không chứng minh nhiều máy/VLAN. Prototype chưa auth/HTTPS, không Internet.
