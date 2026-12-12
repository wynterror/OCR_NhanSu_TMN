# Kiểm tra Docker/LAN và hướng dẫn vận hành

Kiểm tra ngày **2026-11-17**, Asia/Saigon, tại `D:\OCR_Quyet_Dinh`. Chỉ đọc cấu hình/trạng thái và sửa tài liệu; không đổi firewall, Compose, database, volumes, ảnh, power plan hoặc restart dịch vụ.

## Quyết định triển khai hiện tại

**Chưa cho phép go-live với dữ liệu nhân sự thật.** Người dùng xác nhận chưa có CIDR/VLAN chính thức được IT duyệt và yêu cầu chỉ tiếp tục thử nghiệm localhost bằng dữ liệu giả lập khi chưa có xác thực/HTTPS. Không mở thêm quyền mạng. App hiện vẫn bind mọi IPv4 trên host: cần thu hẹp binding trong cửa sổ bảo trì được duyệt; tài liệu này không có nghĩa việc cô lập đã được thực hiện.

IP máy chủ: **192.168.2.188/22**, mask `255.255.252.0`, gateway `192.168.1.1`, Wi-Fi Intel(R) Wi-Fi 6E AX211 160MHz. Ethernet ngắt; `172.25.0.1` thuộc WSL/Hyper-V, không dùng làm URL cho người dùng. Subnet tính được là `192.168.0.0/22`, chưa được phê duyệt. IT cần DHCP reservation hoặc địa chỉ cố định trước khi tạo DNS/rule phụ thuộc IP.

URL hiện hữu: localhost `http://127.0.0.1:8001`; LAN `http://192.168.2.188:8001`. URL LAN chỉ ghi nhận hiện trạng, không phải quyết định mở quyền truy cập.

## Kết quả kiểm chứng

| Kiểm tra | Kết quả và giới hạn |
|---|---|
| GET localhost `/` | **PASS**, HTTP 200, 9.773 byte; dùng urllib tắt proxy để kiểm tra trực tiếp. |
| GET localhost `/api/health` | **PASS**, HTTP 200: `{"database":"postgresql:ok","ocr":"ready","version":"0.2.0"}`. Health thực hiện SELECT 1 và kiểm tra có ngôn ngữ vie; không thay thế test upload/OCR/write hoặc healthcheck container. |
| GET LAN IP `/` và `/api/health` từ host | **PASS**, HTTP 200, cùng health; đã chạy trước khi người dùng thu hẹp phạm vi thử nghiệm về localhost. Self-access không kiểm chứng ingress từ máy khác. |
| Máy khác truy cập health | **Người dùng báo thành công**: trả lời “Đã ok” cho yêu cầu thử từ máy khác. Chưa có response/IP client/VLAN; agent không quan sát trực tiếp. Không suy ra nhiều VLAN/toàn công ty. |
| Listener host | **PASS**: netstat có `0.0.0.0:8001` do com.docker.backend giữ, thêm `127.0.0.1:8001` của wslrelay; DB chỉ thấy `127.0.0.1:5433`. |
| PostgreSQL TCP từ host | **PASS giới hạn host**: localhost:5433 nhận kết nối; LAN IP:5433 trả ConnectionRefusedError. Chưa thử từ client khác hoặc mọi interface/IPv6. |
| Docker đang hoạt động | Docker Desktop và com.docker.backend có process đang chạy; cổng do backend giữ, app/health phản hồi. Người dùng cung cấp app Running, PostgreSQL 17 Healthy. Chưa đọc được State/Health/image version thực tế bằng Docker CLI. |
| Uvicorn trong container | Dockerfile khai báo `uvicorn app.main:app --host 0.0.0.0 --port 8000`; Compose publish vào 8000 và HTTP hoạt động. **Chưa xác minh trực tiếp command/process/socket bên trong container**. |
| Docker CLI | **BLOCKED trong phiên agent**: Get-Command không tìm thấy docker.exe; đường dẫn cài đặt per-user không gọi được, một số truy vấn thư mục/settings bị Access denied. Không kết luận Docker chưa cài; không sửa PATH/quyền. Docker Desktop UI cũng chưa cung cấp được trạng thái runtime có thể kiểm chứng. |
| Firewall profiles | **PASS kiểm tra trạng thái**: Domain/Private/Public đều ON, chính sách BlockInbound/AllowOutbound qua netsh. CIM/Get-NetConnectionProfile/Get-NetFirewallProfile bị Access denied nên chưa xác định profile đang áp dụng/GPO hiệu lực. |
| Firewall rules | **RỦI RO**: netsh trả hai rule local inbound com.docker.backend.exe, profile Public, RemoteIP Any, LocalPort Any, Allow cho TCP/UDP. Không coi hệ thống đã giới hạn theo subnet. Chưa xác minh đầy đủ rule/GPO tác động lên từng luồng. |
| Storage | Compose khai báo bind `./storage:/app/storage`, named volume `pg_data:/var/lib/postgresql/data`; host có 3 file dưới storage/images, tổng 5.607.661 byte, gồm placeholder. Không đọc/ghi nội dung nhân sự vào báo cáo. **Mount runtime, restore và độ bền sau recreate/reboot chưa kiểm chứng**. |
| Authentication/authorization | **BLOCKER**: source không có lớp đăng nhập/phân quyền API; OpenAPI localhost không có security schemes, 0/8 operation khai báo security. Không đọc danh sách nhân sự để thử quyền. |
| HTTPS | **BLOCKER**: Compose/Dockerfile không cấu hình TLS/reverse proxy; endpoint đang dùng HTTP. Chưa có chứng chỉ/DNS được IT duyệt. |
| Tự khởi động | Compose khai báo cả hai service `restart: unless-stopped`. Runtime policy, Docker Desktop autostart và phục hồi sau reboot chưa kiểm chứng. Registry Run được hỏi không có entry Docker Desktop; không đủ để kết luận autostart tắt. |
| Power | Balanced: AC sleep timer 0 (Never); DC 180 giây (3 phút); hibernate timer 0. Lid action/critical battery chưa xác minh. Máy dùng pin vẫn có thể sleep; chưa đạt yêu cầu máy chủ luôn sẵn sàng. |

Không chạy lại pytest/OCR/upload hoặc sửa dữ liệu trong giai đoạn này. Kết quả 67 pytest PASS ở handoff là lịch sử của giai đoạn trước, không phải test Docker/PostgreSQL 17 ở đây. Không reboot/recreate, backup/restore hoặc thay đổi mạng để kiểm thử.

## Xác minh Docker tiếp theo từ terminal có CLI

IT/người vận hành chạy tại workspace trong terminal nhận diện Docker Desktop. Chỉ lấy các trường dưới đây, tránh dump toàn bộ inspect/environment hoặc `docker compose config` chứa credentials:

```powershell
Set-Location D:\OCR_Quyet_Dinh
docker version
docker compose ps
docker inspect --format '{{json .Config.Cmd}}' (docker compose ps -q app)
docker inspect --format '{{json .HostConfig.RestartPolicy}}' (docker compose ps -q app)
docker inspect --format '{{json .HostConfig.RestartPolicy}}' (docker compose ps -q db)
docker inspect --format '{{json .NetworkSettings.Ports}}' (docker compose ps -q app)
docker inspect --format '{{json .NetworkSettings.Ports}}' (docker compose ps -q db)
docker inspect --format '{{json .Mounts}}' (docker compose ps -q app)
docker inspect --format '{{json .Mounts}}' (docker compose ps -q db)
docker inspect --format '{{.State.Health.Status}}' (docker compose ps -q db)
docker compose exec -T db postgres --version
docker compose exec -T app python -c "from pathlib import Path; print(Path('/proc/1/cmdline').read_bytes().replace(bytes([0]), b' ').decode())"
```

Kỳ vọng: app Running, db Healthy, Uvicorn host 0.0.0.0/cổng 8000; mount app trỏ đúng storage của workspace, db dùng named volume tại `/var/lib/postgresql/data`; DB publish chỉ 127.0.0.1. Ghi lại tên volume thực tế (Compose thường thêm project prefix), không đoán tên `pg_data` là tên runtime. `EXPOSE 8000` không tự tạo listener. Kiểm tra socket container nếu command có override. Không restart container chỉ để kiểm chứng binding.

## Cô lập thử nghiệm và firewall do IT thực hiện

1. Trước khi mở LAN, IT xác nhận subnet/VLAN, nhóm người dùng, địa chỉ máy chủ, profile Domain/Private và chính sách GPO. Không mặc định cho phép cả /22, LocalSubnet hoặc Any.
2. Để chỉ thử nghiệm localhost, đề xuất đổi riêng mapping app thành `127.0.0.1:8001:8000` và recreate **app** trong cửa sổ được duyệt; giữ nguyên volume/storage/DB, không dùng down -v. Đây là đề xuất chưa áp dụng. Uvicorn vẫn cần 0.0.0.0 bên trong container.
3. IT rà soát/narrow rule Docker Public Any hiện có và các rule chồng lấn theo chính sách công ty. Một scoped Allow mới không làm mất hiệu lực Allow rộng cũ. Không tự tắt firewall, đổi network category hoặc thêm block rule gây gián đoạn.
4. Khi đã có xác thực/TLS và IT duyệt, chỉ cho phép TCP cổng cần thiết. Nếu reverse proxy khác máy, 8001 chỉ nhận từ IP proxy; người dùng vào 443 của proxy. Nếu proxy cùng host, app bind localhost, chỉ mở 443 trên host theo CIDR được duyệt. Không mở 5433/5432 ra LAN, không port-forward router/Internet.

Mẫu **chỉ để IT chỉnh và chạy với quyền phù hợp**, chưa được thực thi. Với giai đoạn tạm thời được IT cho phép TCP8001, thay mọi placeholder bằng giá trị phê duyệt; không dùng mẫu này để bỏ qua blocker xác thực/TLS:

```powershell
$approvedRemoteCidrs = @('<CIDR_IT_APPROVED_1>', '<CIDR_IT_APPROVED_2>')
$approvedProfile = '<Domain_OR_Private_APPROVED>'
New-NetFirewallRule -Name 'OCR-Approved-TCP8001' `
  -DisplayName 'OCR TCP8001 - IT approved sources' `
  -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8001 `
  -LocalAddress 192.168.2.188 -RemoteAddress $approvedRemoteCidrs `
  -Profile $approvedProfile -EdgeTraversalPolicy Block
```

Đối chiếu [New-NetFirewallRule của Microsoft](https://learn.microsoft.com/en-us/powershell/module/netsecurity/new-netfirewallrule?view=windowsserver2025-ps). Xác minh ActiveStore, address/port/application filters và chính sách GPO sau thay đổi; không chỉ kiểm tra tên rule. [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/) phân biệt bind localhost và bind mọi interface; kiểm tra phiên bản Engine, lưu ý cảnh báo localhost publishing trên Engine cũ hơn 28.

## DNS, HTTPS và quyền truy cập

Phương án đề xuất, chưa cài: `https://ocr.<ten-mien-noi-bo-do-IT-duyet>` → DNS A tới IP được giữ cố định của reverse proxy → HTTPS 443 → FastAPI. IT chọn proxy được quản lý (ví dụ IIS/nginx), chứng chỉ có SAN đúng tên DNS từ CA công ty, triển khai trust trên client và lịch gia hạn. Không bỏ qua lỗi chứng chỉ.

- SSO qua gateway/IdP công ty, nhóm được phép rõ ràng; authorization cho xem/sửa/xuất và ảnh gốc trên mọi API, không chỉ bảo vệ trang HTML. Proxy SSO không tự bổ sung quyền chi tiết/audit cho app. Không dùng header định danh do client tự cung cấp.
- Proxy cùng máy chuyển tiếp tới localhost:8001; proxy trên host khác chỉ được vào 8001 từ IP proxy. Phải chặn đường truy cập trực tiếp bỏ qua đăng nhập.
- Chỉ tin forwarded headers từ địa chỉ proxy thực tế, không cấu hình trust `*` khi upstream còn truy cập trực tiếp. Chuyển tiếp Host/HTTPS scheme đúng; xử lý cookie/session/CSRF nếu bổ sung đăng nhập dùng cookie.
- Giới hạn upload phù hợp trần ứng dụng 15 MiB cộng multipart overhead; timeout upstream cần bao phủ OCR tối đa 50 giây và phần xử lý/lưu. Đo tải đồng thời trước mở rộng; hiện OCR đồng bộ theo request, chưa có queue/rate limit phù hợp triển khai đông người.
- Cần chính sách audit không lộ OCR/PII, retention, mã hóa ổ/backup, credentials riêng không dùng fallback demo, cập nhật image/phụ thuộc và quản lý quyền thư mục. Chưa kiểm chứng các biện pháp này, không đọc .env để kiểm tra mật khẩu.

Tham khảo [FastAPI HTTPS](https://fastapi.tiangolo.com/deployment/https/) và [trusted proxy headers](https://fastapi.tiangolo.com/advanced/behind-a-proxy/).

## Kế hoạch kiểm thử nhiều máy/VLAN

Chỉ tiếp tục kiểm thử mạng sau khi IT cho phép; hiện chỉ thử localhost với dữ liệu giả lập. Không scan các subnet hoặc thử dữ liệu nhân sự thật để chứng minh kết nối.

| Nguồn | Kiểm tra cần ghi nhận | Hiện trạng |
|---|---|---|
| Host localhost | Trang chủ, health trực tiếp không proxy | PASS |
| Host dùng LAN IP | Trang chủ/health | PASS trước khi thu hẹp phạm vi |
| Một client được phép | Health/browser | Người dùng báo “Đã ok”; thiếu VLAN/response |
| Client được phép cùng VLAN | TCP, HTTP(S), DNS, chứng chỉ, đăng nhập | Chưa có bằng chứng xác định VLAN |
| Client được phép khác từng VLAN | Như trên, kèm routing/ACL chiều về | Chưa chạy |
| Client/VLAN không được phép | Bị từ chối ở mạng hoặc authorization | Chưa chạy; IT tổ chức negative test có kiểm soát |
| Client LAN tới PostgreSQL | Không kết nối được cổng DB publish | Chưa chạy từ máy khác |

Ghi thời gian, VLAN/subnet, URL, HTTP status/health và kết quả mong đợi; không gửi credentials/ảnh/nhân sự vào báo cáo. IT có thể dùng `Test-NetConnection <server-IP> -Port <approved-port>` và trình duyệt. ICMP ping thất bại không chứng minh TCP thất bại. Với khác VLAN, kiểm tra routing, ACL hai chiều, proxy công ty, DNS và Wi-Fi client isolation; không tự sửa switch/router. Sau TLS/SSO, kiểm tra người chưa đăng nhập, nhóm được phép/không được phép, truy cập trực tiếp ảnh/API/export và không có đường bypass 8001. Upload/kéo thả/Ctrl+V/chỉnh sửa/XLSX dùng bộ ảnh giả lập trên môi trường test được duyệt.

## Tự khởi động, nguồn điện và giám sát

`restart: unless-stopped` chỉ có tác dụng khi Docker Engine chạy; container bị dừng thủ công có thể tiếp tục ở trạng thái dừng sau daemon restart. Docker Desktop có tùy chọn **Start Docker Desktop when you sign in**, không đồng nghĩa chạy trước đăng nhập. Chưa xác nhận tùy chọn của máy này. Xem [Docker Desktop settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/) và [restart policy](https://docs.docker.com/engine/containers/start-containers-automatically/).

IT cần chốt máy phải phục vụ trước hay sau đăng nhập. Không dùng auto-login như giải pháp mặc định. Nếu cần dịch vụ 24/7 không phụ thuộc phiên desktop, đánh giá máy chủ/VM Linux được IT quản lý với Docker Engine; không tự chuyển nền tảng trong nhiệm vụ này.

AC sleep timer hiện Never nhưng pin chỉ 3 phút: IT cần duyệt chế độ nguồn khi vận hành, kiểm tra nắp máy/sleep/hibernate/critical battery, nguồn ổn định/UPS và lịch cập nhật. Không tắt bảo vệ pin quan trọng. Chưa kiểm chứng máy không sleep trong mọi trường hợp.

Trong lịch bảo trì, ghi baseline bản ghi/hash ảnh test, reboot do người vận hành thực hiện, xác nhận Docker sẵn sàng theo chế độ đăng nhập đã chọn, compose ps/db health, localhost health rồi client được phép và ảnh test vẫn đọc/hash khớp. Chưa làm bài reboot/recreate này. Theo dõi health từ nguồn được duyệt, dung lượng D: và đĩa Docker/volume, lỗi DB/OCR và tuổi backup; health hiện không kiểm tra ghi storage. App chưa có container healthcheck riêng trong Compose; restart policy không tự khắc phục mọi tình huống process còn sống nhưng health lỗi.

## Backup và khôi phục

Named volume DB tách khỏi vòng đời container; bind storage phụ thuộc thư mục D: thực tế. Đây không phải backup chống hỏng ổ, xóa nhầm, Docker reset hoặc mất máy. Không xóa volume, prune/reset Docker hoặc chạy down -v. Xem [Docker volumes](https://docs.docker.com/engine/storage/volumes/).

IT phê duyệt nơi lưu ngoài workspace/Git, mã hóa, ACL, retention và RPO/RTO. Backup cần **cả PostgreSQL và storage/images**, cộng cấu hình/image version để tái lập; secrets lưu qua cơ chế riêng của IT. Không sao chép database files đang chạy bằng Copy-Item để làm backup DB.

Quy trình chưa thực thi: trong cửa sổ tạm ngừng mọi ghi/upload/PATCH đã được duyệt (DB vẫn chạy), dùng pg_dump custom format trong container, copy archive ra host, kiểm tra exit code, copy storage và kiểm hash. pg_dump tạo snapshot nhất quán của DB nhưng không đồng bộ snapshot file ảnh, nên phải phối hợp hai phần. Xem [PostgreSQL 17 pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html).

Mẫu sau chỉ tạo backup khi operator đã chọn đích mới, hợp lệ và có đủ dung lượng/quyền; không chứa mật khẩu, không redirect archive binary qua Windows PowerShell 5.1:

```powershell
$backupRoot = '<IT_APPROVED_BACKUP_ROOT_OUTSIDE_PROJECT>'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backupDir = Join-Path $backupRoot $stamp
New-Item -ItemType Directory -Path $backupDir -ErrorAction Stop | Out-Null
$containerArchive = "/tmp/ocr-$stamp.dump"
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "$1"' sh $containerArchive
if ($LASTEXITCODE -ne 0) { throw 'pg_dump failed; backup incomplete' }
docker compose exec -T db pg_restore --list $containerArchive | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Archive validation failed' }
docker compose cp "db:$containerArchive" (Join-Path $backupDir 'database.dump')
if ($LASTEXITCODE -ne 0) { throw 'Archive copy failed' }
Copy-Item -LiteralPath '.\storage' -Destination (Join-Path $backupDir 'storage') -Recurse -ErrorAction Stop
Get-FileHash -LiteralPath (Join-Path $backupDir 'database.dump') -Algorithm SHA256
```

Archive trong /tmp chứa dữ liệu nhạy cảm; sau khi xác nhận bản off-host hợp lệ, IT xử lý bản tạm theo chính sách lưu giữ, không tự xóa dữ liệu đang dùng. Hash manifest ảnh và log backup phải nằm trong vùng được bảo vệ, không đưa lên Git. Kiểm tra pg_restore --list chỉ xác minh đọc archive, không chứng minh restore thành công. Thử restore vào database/volume và storage root **mới, cô lập**, kiểm số bản ghi, SHA-256, DATE, original image và health; tuyệt đối không restore đè production. Chưa có backup hoặc restore drill thành công trong phiên này.

## Thông tin cần IT cung cấp

- CIDR/VLAN được duyệt, nhóm người dùng và quyền xem/sửa/xuất; yêu cầu cho phép/từ chối giữa các VLAN.
- IP cố định/DHCP reservation, DNS nội bộ, profile/GPO và xử lý rule Docker Public Any hiện hữu.
- Vị trí reverse proxy, chứng chỉ/CA/renewal, IdP/SSO và chính sách authorization/audit.
- Quyền kiểm tra Docker CLI/runtime mounts, chế độ tự khởi động trước/sau đăng nhập, máy chủ luôn bật và power policy.
- Vùng backup mã hóa/off-host, retention, RPO/RTO và lịch restore/reboot drill; môi trường test riêng và đầu mối kiểm thử từng VLAN.

Tiếp tục từ [SESSION_HANDOFF.md](SESSION_HANDOFF.md); xác minh lại IP/runtime trước mọi thay đổi. Không coi các bước đề xuất trong tài liệu là đã triển khai.
