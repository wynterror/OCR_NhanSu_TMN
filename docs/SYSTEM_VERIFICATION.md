# Báo cáo kiểm chứng hệ thống — cập nhật 2026-11-30

## 2026-11-30 — v0.5.3 `DEPLOYMENT SUCCESS`

| Kiểm tra | Kết quả |
|---|---|
| Tái hiện v0.5.2 | Edge/Chrome cùng nhận 2 sự kiện dán tin cậy, mỗi lần có 1 ảnh Windows. Sau lần thứ hai chỉ còn ảnh xem trước và hàng đợi rỗng. |
| Ctrl+V qua IP LAN | Edge 158.0.4370.45 và Chrome 158.0.8127.38 đều nhận 5 lần dán bitmap từ clipboard Windows qua HTTP, giữ đủ 5 ảnh, bỏ qua khi dán lại. Có ảnh chụp hàng đợi 1/3/5. |
| Windows Explorer | Chọn 2 PNG, Ctrl+C trong baseline và dùng lệnh Copy thật của Explorer khi hậu kiểm bản mới. Edge/Chrome đều nhận `files.length=2`, v0.5.3 thêm đúng 2 ảnh. |
| Frontend và OCR thật | 66 PASS mỗi trình duyệt, 0 FAIL/SKIP. Cùng image production trong Docker cô lập, mỗi trình duyệt bấm Ctrl+V 5 lần, sau đó một lần nhận diện gửi 5 POST và lưu đủ 5 hồ sơ. Khoảng 7,10 giây Edge và 7,59 giây Chrome từ lúc bắt đầu nhận diện. |
| Regression PostgreSQL | 401 pytest PASS, 0 FAIL/ERROR/SKIP. Recovery sau mất phản hồi và restart, retry riêng ảnh lỗi, SHA-256, OCR ba loại, Cấp bậc, Thu hồi/Khôi phục và xóa lẻ/lô đều đạt. Excel live giữ ba sheet 8/7/5 cột. |
| Backup và LAN | Backup mới restore PostgreSQL 17.12 và boot rollback v0.5.2 PASS. READY khớp source và fingerprint. PostgreSQL Healthy, khớp 35 hồ sơ, 36 tệp, audit và biên nhận xóa. Nghiệm thu live chỉ đọc từ máy chủ, 0 lỗi console và 0 dòng runtime nghiêm trọng. |

Hai lần thử Docker đầu dừng vì locator trỏ vào radio lọc thu hồi bị nhãn
phủ. Chạy lại bằng thao tác bấm nhãn hiển thị đã đạt trên cả hai browser.
Thử nghiệm LAN dùng bitmap minh họa và các cửa sổ test. Hậu kiểm Explorer
dùng lệnh Copy nguyên bản trên hai file đã chọn sau khi Windows từ chối
đưa cửa sổ Explorer lên foreground để gửi Ctrl+C.

Bằng chứng `.cache/v053-lan-deployment-result.json`, ảnh 1/3/5 ở
`.cache/v053-screenshots/{msedge,chrome}/` và kết quả Docker ở
`.cache/v053-browser-linux-{msedge,chrome}.json`.

## 2026-11-30 — v0.5.2 `DEPLOYMENT SUCCESS`

| Kiểm tra | Kết quả |
|---|---|
| Tái hiện v0.5.1 | Edge/Chrome qua IP LAN nhận 5 tệp và hiện đủ 5 hàng khi chọn cùng lúc. Hai lần chọn một tệp qua Chọn/Đổi ảnh chỉ đổi preview. Nút thêm không có và asset `1644243ceeeeb6c1` khớp source. |
| Frontend | Edge 158.0.4370.45 và Chrome 158.0.8127.38 đều 63 PASS, 0 FAIL/SKIP. Thêm một ảnh vào preview, kéo thả 5 ảnh, giữ 20 ảnh khi từ chối ảnh 21, bỏ từng ảnh và dọn hàng đợi đều đạt. Ở 390 px, nút nhận diện nằm trước danh sách. |
| Docker Linux và PostgreSQL 17.12 riêng | Hai trình duyệt chạy đúng image rollout. Một click gửi 5 POST và lưu 5 hồ sơ. Lô 5 + 10 gửi 15 POST, lưu 15 hồ sơ, đối chiếu byte 15 ảnh. Lô 20 ảnh khác SHA lưu đủ. UNKNOWN cần đối chiếu, tệp lỗi không chặn tệp sau. Các ảnh minh họa Nhân viên mới vẫn yêu cầu xác nhận. |
| Retry và regression | Retry riêng ảnh lỗi, refresh khi xử lý và sau khi hoàn tất, mất phản hồi sau commit, restart app và đối chiếu SHA-256 PASS. 401 pytest PASS, 0 FAIL/ERROR/SKIP. OCR Điều chuyển, hai ảnh Bổ nhiệm thật, Nhân viên mới, Cấp bậc, Thu hồi/Khôi phục, xóa lẻ/lô và Excel 8/7/5 PASS. |
| Thời gian và RAM | Edge/Chrome lần lượt 10,22/9,76 giây cho 5 ảnh minh họa, 25,49/25,33 giây cho 15 ảnh minh họa và khoảng 80,4 giây cho lô 20 ảnh. Peak cgroup app 216,89/217,09 MiB. Hai stack chạy đồng thời trong lần đo. |
| Backup và READY | Backup mới `.cache/deployment-backup-20261130T071947Z-da121c31` có 35 hồ sơ và 36 tệp. Restore PostgreSQL 17.12, chạy lại schema 6, so khớp UID/GID và boot image rollback v0.5.1 PASS. READY kiểm lại khi triển khai. |
| LAN | App `a30bf7e64a83` đúng image `b6dd2eb23537`. PostgreSQL Healthy, giữ nguyên container, volume, cổng loopback và storage bind. Hậu kiểm khớp 35 hồ sơ, 36 tệp, audit và biên nhận xóa. Workbook live đúng ba sheet 8/7/5. Edge/Chrome chỉ đọc qua IP LAN từ máy chủ, 0 lỗi console và 0 dòng lỗi runtime nghiêm trọng. |

Ảnh chụp A–G từ Docker cô lập chỉ dùng ảnh minh họa. Thứ tự ảnh là chưa chọn,
5 ảnh, 15 ảnh, nút nhận diện 15 ảnh, đang OCR, đủ 15 kết quả và 20 ảnh.
Xem `.cache/v052-screenshots/{msedge,chrome}/`. Playwright mở picker
qua nút thật và xác minh chế độ multi-select. Thao tác Ctrl/Shift trong hộp
thoại Windows bằng tay và truy cập từ máy/VLAN khác chưa được kiểm thử.

Bằng chứng tổng hợp `.cache/v052-lan-deployment-result.json` và hai báo cáo
`.cache/v052-final-browser-linux-{msedge,chrome}.json`.

## 2026-11-30 — v0.5.1 `DEPLOYMENT SUCCESS`

| Kiểm tra | Kết quả |
|---|---|
| PostgreSQL 17.12 riêng | 401 pytest PASS, 0 FAIL/ERROR/SKIP. Restore snapshot và lặp startup schema 6 PASS, giá trị số quyết định lịch sử giữ nguyên. |
| Bổ nhiệm và regression | Hai ảnh gốc PASS các trường trong Điều 1. Ngày ký viết tay vẫn REVIEW. Excel live đúng ba sheet 8/7/5 cột, SĐT là text. Transfer, Nhân viên mới, grade, duplicate, Thu hồi/Khôi phục và xóa lẻ/lô PASS. |
| Browser | Edge và Chrome 62 PASS mỗi trình duyệt với API giả lập. Docker riêng với API thật PASS lô 2/5/20 và cả ba loại tài liệu. Một ảnh lỗi hoặc UNKNOWN không chặn các ảnh sau. |
| Khôi phục | Driver gây timeout một ảnh, giữ phản hồi của ảnh đã commit và restart app test. Refresh tra SHA-256 để lấy lại hồ sơ đã lưu. Retry chỉ ảnh lỗi, refresh sau hoàn tất giữ kết quả. Upload trùng cùng lô và trùng PostgreSQL không tạo bản ghi mới. |
| Thời gian và RAM | Edge/Chrome lần lượt 9,8/8,6 giây cho ca 2 ảnh có restart/retry, 17,9/11,0 giây cho ca 5 tệp gồm thao tác nghiệm thu, 64,1/50,6 giây cho 20 ảnh khác SHA. Peak cgroup của container app 217,48 MiB, ngoài PostgreSQL và trình duyệt. |
| Backup và READY | Backup `.cache/deployment-backup-20261130T062813Z-3be336f5` có 34 hồ sơ và 35 file. Restore, schema 6 và boot rollback v0.5.0 PASS. READY mới và toàn bộ fingerprint khớp khi deploy. |
| LAN | App `da7067151d9b` đúng image đã kiểm thử, giữ DB container, volume và storage. Hai hồ sơ Bổ nhiệm hiện đúng. Edge/Chrome qua IP LAN từ máy chủ kiểm thử chỉ đọc, giới hạn 20 ảnh và bỏ ảnh ở trình duyệt, 0 lỗi console. Log app 0 lỗi nghiêm trọng trong cửa sổ nghiệm thu. |

Bằng chứng `.cache/v051-lan-deployment-result.json`,
`.cache/v051-browser-linux-{msedge,chrome}.json` và
`.cache/system-verification-d12e04baeef34a55b2da6d3a2fadc5a9/summary.json`.
Tất cả thử nghiệm ghi/xóa dùng stack riêng. Nghiệm thu production theo IP LAN
từ máy chủ, chưa thử từ máy hoặc VLAN khác.

## 2026-11-30 — Triển khai v0.5.0 `DEPLOYMENT SUCCESS`

| Kiểm tra | Kết quả |
|---|---|
| Backup và READY | Snapshot `.cache/deployment-backup-20261130T022532Z-90dfaeae` đã restore, thử migration 6 và boot rollback v0.4.5 trên PostgreSQL 17.12 riêng. Fingerprint khớp khi deploy. READY mới `.cache/deployment-readiness-20261130-093956-5ac69741.json` PASS và được kiểm tra lại trước khi thay app. |
| Runtime | App `0a05d0a6549d` đúng image `f0c4960d96c3`. PostgreSQL 17.12 container `2ebebb0be61b` Healthy. Giữ volume, storage bind, địa chỉ publish DB qua loopback. Một marker schema 6 và hai cột ngày DATE. Không thấy dòng ERROR/CRITICAL/Traceback trong cửa sổ nghiệm thu. |
| Dữ liệu và Excel | Khớp fingerprint 32 hồ sơ, SHA-256 33 file, lifecycle/grade audit, 29 biên nhận xóa lẻ và 2 biên nhận xóa lô. Workbook live đúng ba sheet 9/7/5 cột. |
| Edge và Chrome qua IP LAN | Cả hai trình duyệt tải đúng v0.5.0 từ máy chủ và không có lỗi console. Tab Bổ nhiệm khớp 0 hồ sơ production. Batch, mở và sửa từng kết quả, giới hạn 20 ảnh và hiển thị hồ sơ mẫu được kiểm tra trên asset LAN với mọi yêu cầu ghi giả lập được chặn tại trình duyệt. |
| Regression cô lập | 399 pytest PASS, 0 FAIL/ERROR/SKIP. Edge/Chrome trên đúng image với PostgreSQL riêng PASS batch 4 ảnh thật thuộc ba loại và một tệp hỏng. Hai ảnh Bổ nhiệm vẫn đưa ô viết tay chưa chắc vào REVIEW. Không thử ghi/xóa hồ sơ production. |

Bằng chứng tổng hợp trong `.cache/v050-lan-deployment-result.json`. Đã xác
minh qua địa chỉ LAN từ máy chủ. Chưa kiểm thử từ máy/VLAN khác.

## 2026-11-30 — Đối chiếu Bổ nhiệm v0.5.0, READY chưa rollout

- Ảnh số 1 có năm lần xuất hiện của tên với cùng dấu in. Tesseract Docker
  khớp cả năm lượt. Nhãn theo ảnh gốc lưu riêng trong
  `.cache/v050-appointment-ground-truth.private.json`. Lỗi của bản chép
  trước được ghi trong fixture. Tên nhân sự chính thức và xác nhận sửa tên
  chưa có bằng chứng riêng.
- Crop ô số quyết định và dòng ngày ký bằng Tesseract 5.3.0, PSM 7/13.
  Số quyết định cho kết quả mâu thuẫn giữa lượt đọc. OCR riêng chữ số
  tháng trả rỗng ở cả hai ảnh. Cả bốn ô vẫn REVIEW, kiểm thử lưu giá trị
  đối chiếu từ ảnh và xuất bản ghi đã xác nhận thành công.
- 399 pytest PASS, 0 FAIL/ERROR/SKIP với PostgreSQL 17.12 riêng. Image
  candidate `f0c4960d96c3` PASS API hai ảnh thật, workbook ba sheet 9/7/5 cột,
  hồi quy Điều chuyển, Nhân viên mới, grade, duplicate và lifecycle.
  Edge/Chrome mỗi trình duyệt 62 PASS với API giả lập. Test end-to-end
  Docker + PostgreSQL riêng trên cả hai trình duyệt PASS batch hỗn hợp.
- Snapshot `.cache/deployment-backup-20261130T022532Z-90dfaeae` chứa 32 hồ sơ
  và 33 file. Restore, migration 6 và boot rollback app `3e2557e8d33a` PASS.
  Fingerprint live khớp snapshot khi guard READY chạy lúc 09:31 giờ Việt Nam.
  Production tiếp tục v0.4.5; không ghi/xóa hồ sơ production và chưa rollout.

Bằng chứng gồm `.cache/v050-ground-truth-candidate-proof.json`,
`.cache/v050-ground-truth-browser-linux-{msedge,chrome}.json`,
`.cache/system-verification-8985ba24f71349cd94524dfd50c452fc/summary.json`
và `.cache/deployment-readiness-20261130-093137-5ba4389e.json`.

## 2026-11-30 — v0.5.0 candidate

| Kiểm tra | Kết quả |
|---|---|
| PostgreSQL 17.12 riêng | 399 pytest PASS, 0 FAIL/ERROR/SKIP. Restore snapshot 30 hồ sơ, kiểm SHA-256 ảnh và thử migration 6 hai lần. Các cột Bổ nhiệm mới nullable, `ngay_ky` và `ngay_hieu_luc` kiểu DATE, dữ liệu cũ giữ nguyên. |
| Docker Linux | Image `f0c4960d96c3` đọc cả hai ảnh Bổ nhiệm, đúng loại, ranh giới Điều 1, hai chức vụ, hai cấp bậc và ngày hiệu lực. Hai ảnh có số quyết định và ngày ký viết tay cần đối chiếu. Hai hồ sơ lưu lại thành công sau đối chiếu và xuất vào đúng sheet. Các ca Điều chuyển, Nhân viên mới, duplicate, grade, thu hồi/khôi phục và xóa lẻ/lô cũng PASS. |
| Frontend | Edge 62 PASS và Chrome 62 PASS với API giả lập. Cả hai chạy lại trên Docker Linux + PostgreSQL 17 thật, xử lý 5 tệp thuộc 3 loại, gồm một tệp hỏng. Các hồ sơ còn lại mở và chỉnh sửa độc lập, 0 lỗi JavaScript. |
| Workbook | Đúng ba sheet có sẵn và 9/7/5 cột. Ngày ký và ngày hiệu lực là ô ngày riêng định dạng `dd/mm/yyyy`. Ca pytest dùng hai ngày khác nhau để bắt lỗi gộp trường. SĐT là chuỗi, giữ số 0 đầu. XLSX bỏ hồ sơ REVIEW chưa xác minh và hồ sơ đã thu hồi. |
| Backup và rollback | Snapshot 30 hồ sơ, 31 file. Rollback v0.4.5 `3e2557e8d33a` boot trên bản restore schema 6 và đọc lại toàn bộ hồ sơ/ảnh. Guard READY và đối chiếu đúng candidate PASS. |
| Production | Health trả phiên bản v0.4.5. Không ghi/xóa hồ sơ production trong nghiệm thu. |

Bằng chứng trong `.cache/v050-candidate-proof.json`,
`.cache/v050-browser-linux-{msedge,chrome}.json`,
`.cache/system-verification-2926f4cffd1b49259d542d5f67400b90/summary.json`
và `.cache/deployment-readiness-20261130-091651-792be4a1.json`.
Kết quả OCR gốc và ảnh phóng to chỉ ở thư mục `.cache` riêng.

Các lệnh kiểm chứng candidate từ thư mục dự án:

```powershell
.\.venv\Scripts\python.exe scripts\verify_candidate_runtime.py --image ocr-quyet-dinh:candidate-v050 --report .cache/v050-candidate-proof.json --appointments --prominent-poster --employee-regressions
.\.venv\Scripts\python.exe scripts\run_grade_browser.py --image ocr-quyet-dinh:candidate-v050 --report .cache/v050-browser-linux-msedge.json --appointment-batch
```

## 2026-11-30 — v0.4.5 `DEPLOYMENT SUCCESS`

| Kiểm tra | Kết quả |
|---|---|
| Pytest và PostgreSQL 17.12 | 389 PASS, 0 FAIL/ERROR/SKIP trên PostgreSQL riêng. Restore snapshot và kiểm tra migration/schema 5 PASS. Bằng chứng `.cache/system-verification-8a5a4c72315b429f81322154713c2a5a/summary.json`. |
| Candidate Docker Linux | Image `279b1723b932` kiểm chứng gói source, OCR thật Điều 1 và poster ba bố cục, API duplicate, grade confirmation/manual override, Thu hồi/Khôi phục, xóa lẻ/lô trên dữ liệu giả lập và Excel ba sheet. Bằng chứng `.cache/v045-candidate-proof.json`. |
| Benchmark OCR | 9 poster thật, cùng traineddata và Tesseract 5.3.0. Giữ tên 4/9, tăng chức vụ 8/9 → 9/9 và đề xuất cấp bậc 2/9 → 9/9. Mẫu Điều 1 khớp sáu trường và văn bản. Xem [chi tiết](EMPLOYEE_OCR_V045.md). |
| Edge/Chrome | 59 PASS, 0 FAIL/SKIP mỗi trình duyệt với API giả lập. Nghiệm thu chỉ đọc qua IP LAN từ máy chủ ở 1366 và 390 px. Cả hai tải v0.4.5, mở hồ sơ cũ, tự chọn đề xuất 3A với yêu cầu xác nhận và có 0 yêu cầu ghi. |
| Backup và rollback | `.cache/deployment-backup-20261130T012926Z-2bd44f05` đã restore. Cấu hình/effective user và boot rollback v0.4.4 `4b95816b0f96` trên mạng/DB riêng PASS. READY PASS, chỉ cập nhật service app. |
| Production | App `c808e26b3172`, PostgreSQL `2ebebb0be61b` Healthy và giữ volume. Fingerprint 29 hồ sơ, 30 file, 29 biên nhận xóa lẻ và 2 biên nhận lô khớp. Health/OpenAPI, lọc và Excel 0/7/5 cột PASS. 0 dòng ERROR/CRITICAL/Traceback trong cửa sổ nghiệm thu. |

Bằng chứng tổng hợp trong `.cache/v045-deployment-result.json`. Không dùng hồ
sơ thật để kiểm thử ghi/xóa. Chưa kiểm chứng từ máy khác hoặc VLAN khác.

## 2026-11-28 — Rollout tiếp nối v0.4.4 `DEPLOYMENT SUCCESS`

| Kiểm tra | Kết quả |
|---|---|
| Backup | `.cache/deployment-backup-20261128T023834Z-8fec3fa4`, 09:38:34 giờ Việt Nam, 27 hồ sơ (25 hiệu lực, 2 thu hồi), 28 file. |
| Restore và migration | PostgreSQL 17.12 cô lập. Restore, migration 5 hai lần và đối chiếu snapshot PASS. Hai hồ sơ khớp timestamp/lý do trong audit. Hai bảng biên nhận/phạm vi lô, hai khóa ngoại audit và năm index đã kiểm tra. |
| Rollback | Image v0.4.3 `03cf2db32960`, kiểm metadata/startup và boot cô lập trên schema 5 PASS. Không cần rollback production. |
| Regression | 376 pytest PASS, 0 FAIL/SKIP. Proof image candidate Linux trước rollout có OCR, cấp bậc, Thu hồi/Khôi phục, xóa lẻ, xóa lô, duplicate và Excel. |
| READY và Docker | Fingerprint mới khớp trước lần thay app. Không có rollout song song. App `a73e8d9cf7b6`, PostgreSQL Healthy giữ container/volume, schema 5 và runtime OCR đã xác minh. |
| API và web LAN | Health và OpenAPI PASS. Edge/Chrome truy cập IP LAN từ máy chủ bằng phiên vô danh, chỉ GET/HEAD. Kiểm tra chọn từng dòng và cả trang với hai hồ sơ thu hồi. Chọn toàn bộ 51 hồ sơ và xác nhận dùng fixture cục bộ với asset LAN. Giới hạn 100 và TTL 600 giây đã kiểm tra trên image live. |
| Dữ liệu production | Fingerprint 27 hồ sơ, audit thu hồi/cấp bậc và 26 biên nhận xóa khớp. Đối chiếu SHA-256 của 28 file. Excel ba sheet với 0/7/5 cột. 0 lỗi runtime nghiêm trọng trong cửa sổ nghiệm thu. |

Bằng chứng tổng hợp trong `.cache/bulk-v044-resume-deployment-result.json`.
Nghiệm thu không gửi yêu cầu ghi hoặc xóa tới production. Chưa kiểm tra
từ máy khác hoặc VLAN khác.

## 2026-11-28 — Kiểm tra sau phê duyệt v0.4.4, `BLOCKED_BY_STALE_BACKUP`

READY được kiểm tra lại sau khi người dùng phê duyệt. Guard trả
`NOT_READY` vì fingerprint hồ sơ khác snapshot đã kiểm chứng. Cả hai
bên vẫn có 27 hồ sơ. Production có 25 đang có hiệu lực và 2 đã thu hồi,
với hai sự kiện thu hồi sau thời điểm backup. Hash của 28 file khớp.
LAN vẫn chạy v0.4.3, PostgreSQL Healthy, schema 4. Rollout và nghiệm thu
v0.4.4 trên LAN chưa diễn ra. Các lần xóa kiểm thử ở checkpoint trước
chỉ chạy trên database và storage cô lập.

## 2026-11-28 — Kiểm chứng candidate v0.4.4 trước phê duyệt

| Kiểm tra | Kết quả |
|---|---|
| PostgreSQL 17.12 riêng | 376 pytest PASS, 0 FAIL/SKIP. Khóa phạm vi, hồ sơ ACTIVE/RESTORED, hết hạn, xung đột với Khôi phục, idempotency, rollback và ảnh dùng chung/PENDING. `system-verification-11187bc7532f4f77874889df71a1073e/summary.json` trong `.cache/`. |
| Trình duyệt | Edge và Chrome 58 PASS mỗi trình duyệt với API giả lập. Kiểm tra 51 hồ sơ qua hai trang, chọn một phần, đổi trang/tìm kiếm/bộ lọc, chặn submit lặp và màn hình 390 px. Log `.cache/bulk-v044-{msedge,chrome}.log`. |
| Docker Linux riêng | Xóa lẻ và xóa lô qua API. Edge dùng app và PostgreSQL thật trên stack riêng, chọn và xóa hai hồ sơ giả lập, kiểm tra file và biên nhận. OCR, cấp bậc, Khôi phục và Excel ba sheet đều PASS. `.cache/bulk-v044-{candidate,browser}.json`. |
| Backup và rollback | Backup mới gồm 27 hồ sơ và 28 file. Restore PostgreSQL 17, migration 5 lặp và boot image rollback v0.4.3 đều PASS. Đã gỡ hai bridge rollback test cũ, chỉ gắn container test đã dừng, để có mạng cho phép thử. |
| LAN | Auto-review từ chối lệnh rollout vì cần xác nhận rõ việc cho mọi client LAN xóa theo lô. Health/OpenAPI sau đó xác nhận vẫn v0.4.3, PostgreSQL Healthy. Chưa deploy candidate hoặc migration 5 lên LAN. |

Mọi xóa trong kiểm thử sử dụng hồ sơ giả lập ở môi trường riêng.

## 2026-11-28 — v0.4.3, Xóa hẳn LAN `SUCCESS`

| Kiểm tra | Kết quả và bằng chứng trong `.cache/` |
|---|---|
| PostgreSQL 17.12 riêng | 365 pytest PASS, 0 FAIL, 0 SKIP. Gồm xóa vô danh với địa chỉ LAN mô phỏng, trạng thái, xác nhận, rollback giao dịch, tranh chấp và ảnh dùng chung. `system-verification-054a7c721fba4bfa8fdf2ff7bb9e62e8/summary.json`. |
| Candidate Linux | API thật với OCR Điều 1, Nhân viên mới, grade, Thu hồi/Khôi phục, Excel và xóa hẳn dữ liệu giả lập. `permanent-lan-v043-candidate.json`. |
| Trình duyệt và app riêng | Edge xác nhận, xóa hồ sơ giả lập, ảnh biến mất và audit `ANONYMOUS_LAN`. `permanent-lan-v043-browser.json`. Bộ regression Edge và Chrome 55 PASS mỗi trình duyệt. |
| Backup và rollback | Backup mới `deployment-backup-20261128T014646Z-0cc4e855`. Restore, migration lặp, kiểm UID/GID và khởi động image rollback v0.4.2 trên bản restore riêng đều PASS. Hai bridge rollback test cũ đã dừng được gỡ sau khi Docker báo cạn dải địa chỉ. |
| Dữ liệu sau rollout | DB/volume giữ nguyên, schema 4, fingerprint 53 hồ sơ/audit và SHA-256 54 file khớp backup. Excel ba sheet, 7 cột Điều chuyển và 5 cột Nhân viên mới. `deployment-check-after-6c249b0fcfb64b6ab668a44a277b9843.json`. |
| LAN | App `dc658a0e4c8a` v0.4.3, image `86fed0ab2b70`, PostgreSQL Healthy, 0 lỗi runtime nghiêm trọng. Edge/Chrome từ máy chủ qua IP LAN ở phiên vô danh, chỉ GET/HEAD, menu và hộp thoại PASS. `permanent-lan-v043-live-*.json`. |

Không gửi DELETE production trong nghiệm thu. Kết quả trình duyệt dùng URL
LAN từ máy chủ chưa xác nhận đường truy cập từ máy khác hoặc VLAN khác.

## 2026-11-28 — Xóa hẳn hồ sơ đã thu hồi, `BLOCKED_BY_AUTH`

| Kiểm tra | Kết quả |
|---|---|
| Pytest với PostgreSQL 17.12 Docker riêng | 365 PASS, 0 FAIL, 0 SKIP, gồm 58 bài tích hợp và 6 bài kiểm tra file xóa an toàn. |
| Quyền và giao dịch xóa | Admin giả lập, từ chối vô danh/USER, Origin sai, hồ sơ còn hiệu lực/đã khôi phục và lần thu hồi cũ. Kiểm tra rollback, xóa đồng thời, Khôi phục đồng thời và tải lại cùng SHA. |
| Xóa ảnh | Kiểm tra file còn tham chiếu, xóa đúng ảnh, retry sau lỗi I/O, đường dẫn sai, hash không khớp và symlink. |
| Microsoft Edge 158.0.4370.45 và Chrome 158.0.8127.38 | 55 PASS, 0 FAIL, 0 SKIP mỗi trình duyệt. API giả lập, có menu theo quyền, nhập xác nhận, chặn gửi lặp, viewport 390px, tìm kiếm/phân trang, lỗi và biên nhận `PENDING`. |
| Regression | OCR Điều 1, OCR Nhân viên mới, phân cấp/xác nhận, upload trùng SHA, Thu hồi/Khôi phục và workbook Excel ba sheet qua bộ kiểm thử. |
| Restore và migration | PASS với bản sao backup ngày 2026-11-27. Fingerprint 50 hồ sơ và các audit khớp, 50 ảnh tham chiếu khớp SHA-256. Kiểm riêng tồn kho và SHA-256 đủ 51 file của snapshot. |
| LAN chỉ đọc | v0.4.2, PostgreSQL/OCR OK và OpenAPI có revoke/restore. Phiên này chưa triển khai endpoint xóa hẳn hoặc migration 4 lên LAN. |

Runner `scripts/verify_postgres17_backup.py` được chạy với `--backup
.cache/permanent-delete-pg17-input-20261128` (bản sao riêng). Báo cáo và
JUnit ở `.cache/system-verification-3cf62892ff594629a45f65f3f09d467c/`.
Hai browser dùng `node --test tests/frontend.test.cjs`, lần lượt đặt
`BROWSER_CHANNEL=msedge` và `BROWSER_CHANNEL=chrome`. Log riêng ở
`.cache/permanent-edge.log` và `.cache/permanent-chrome.log`.

Không có test xóa trên dữ liệu production hoặc bản restore production.
Phiên này chưa tạo backup mới hay kiểm chứng lại rollback image cho
rollout. Xem điều kiện kích hoạt tại [Xóa hẳn](PERMANENT_DELETE.md).

## v0.4.2 — OCR nhiều bố cục và grade tự chọn

349 pytest PASS trên PostgreSQL 17.12 riêng. Edge và Chrome đều 52 PASS.
Upload bằng Docker API riêng kiểm ảnh thật A/B/C và đề xuất cấp 5 của ca
QA - QC tổng hợp. Live v0.4.2 và tag Compose mặc định cùng image. Restore,
boot rollback, 50 hồ sơ, 36 audit hiệu lực, 51 file ảnh và Excel 3 sheet
đều đã đối chiếu. Xem [báo cáo chi tiết](EMPLOYEE_OCR_V042.md).

## v0.4.1 — poster có vùng tên/chức vụ ngoài khung

338 pytest PASS, 0 FAIL, 0 ERROR, 0 SKIP trên PostgreSQL 17.12 riêng.
Restore, lặp migration và boot rollback trên backup cùng phiên đều PASS.
Nghiệm thu Docker Linux gồm năm poster và một Quyết định OCR từ ảnh gốc,
upload poster mới qua API vào PostgreSQL riêng, xem crop, kiểm SHA và grade.
Docker LAN v0.4.1 đã chạy đúng candidate, Edge trên máy chủ đạt kiểm tra
GET-only. Đối chiếu 44 hồ sơ, 35 audit và 45 file ảnh đạt. Kết quả chức vụ,
độ khớp trước/sau, giới hạn chữ nghệ thuật và lệnh kiểm chứng tại
[PROMINENT_POSTER_OCR.md](PROMINENT_POSTER_OCR.md).

## v0.4.0 — cấp bậc Nhân viên mới, schema3 và nghiệm thu LAN

Baseline source253 PASS. Full mới321 PASS/0 FAIL/ERROR/SKIP PostgreSQL17.12 riêng
(276 unit/regression +45 integration). Mapping/evidence gate/manual preservation,
server enum/extra rejection, draft/confirmation/audit, Excel3 sheet7/5 và các
regression OCR/classifier/Điều1/storage/duplicate/revoke/restore chạy thực tế.
Targeted69 PASS; pip check/compileall/PowerShell5.1 parse PASS. TestClient warning
hiện có không được coi là lỗi test; không thay integration bằng mock.

Edge49/Chrome49 frontend PASS mỗi browser (API mocked, không gọi là PostgreSQL
test). `run_grade_browser.py` + `verify_grade_browser.cjs` chạy **browser thật +
API Docker Linux + PostgreSQL17 mới**: upload poster giả lập đầy đủ, OCR/type,
grade suggest/confirm/manual/audit, history8, native reason validation, soft
revoke/restore, duplicate không tự restore, ảnh/hash, XLSX3 sheet/7+5, responsive.
Proof `.cache/grade-real-browser-acceptance.json` PASS, test app/DB đã dừng,
không mount production; app test chỉ publish localhost.

Backup mới `.cache/deployment-backup-20261127T083142Z-5bfc96d3`43 hồ sơ/35 audit/
44 file: checksum/restore/migrate idempotent/không backfill/rollback boot đã đạt
trên PG17 riêng; report `.cache/system-verification-7c980be0fa5b42a58f4d3eb75d891549`.
Rollback effective user/ENV/startup/ID/label được xác minh Docker thật, không
bypass guard. Candidate proof `.cache/grade-candidate-proof-final.json` kiểm
Linux OCR/API/grade/Excel thật, exact package/source/image, containers đã dừng.

Lượt full chốt source cuối sau rollout cũng321 PASS/0 FAIL/ERROR/SKIP, kèm
restore/migrate/rollback boot: `.cache/system-verification-9f0a2bbd385b4ce78fe579f1bd10c887`.
Manifest backup hiện trỏ lượt này. Lượt bổ sung trước đó gặp Docker hết address
pool trước pytest; chỉ gỡ đúng mạng test thất bại không endpoint của phiên này,
giữ container/volume/dữ liệu, rồi chạy lại đạt; không prune production.

Deployment `.cache/grade-deployment-result.json` SUCCESS: live health0.4.0/schema3,
image7b86690ef1ec; PostgreSQL17.12 Healthy/DB container-volume cũ.43 hồ sơ/35 audit/
44 file nguyên fingerprint/hash, grade legacy NULL/audit grade0, không có severe
runtime errors. Edge/Chrome qua LAN URL trên máy chủ GET-only PASS,4 fields/ROI/
assets200/focus/workflow01→04. Không chứng minh lại máy khác hoặc các VLAN.

Năm ảnh thật chạy riêng, không upload production. Bốn poster Windows/Linux cùng
12 giá trị, tên2/4/chức vụ4/4/ngày4/4, cả4 REVIEW; Điều1 không đổi. Module OCR,
classifier/extractor/ROI/ranking/document_processing giữ SHA baseline. Không
claim CER/WER/accuracy tổng quát hay tên đã đúng hoàn toàn.

Các lỗi trung gian không bị bỏ qua: contracts cũ2 assertions đổi theo feature;
test browser dùng internal network không tới host được, sửa bằng dedicated bridge
với localhost-only app/DB private; fixture LAN crop đầu không có ROI đổi sang
fake verified ROI; report migration2/column4 ghi cứng đã sửa thành số thực3/5 và
nghiệm thu lại. Chi tiết vận hành/ảnh trước-sau/danh sách file trong
[EMPLOYEE_GRADE.md](EMPLOYEE_GRADE.md), trạng thái tiếp nối trong handoff.

Các báo cáo v0.3.3 trở về trước dưới đây giữ làm lịch sử.

## v0.3.3 — candidate ranking/model và production chỉ đọc

Full253 PASS/0 FAIL/ERROR/SKIP private PostgreSQL17.12:212 unit/regression và41 integration PostgreSQL. Một số test dùng OCR stub để tách lỗi API, accuracy engine đo riêng trên5 ảnh thật (4 poster+1 Điều chuyển). Edge45/Chrome45 PASS mỗi browser, PS5.1 parse/guard tests, pip check/compileall PASS. Còn TestClient warning. Không cộng test lặp vào tổng.

Private Linux candidate proof `.cache/ranking-candidate-proof-final.json` PASS: package bytes/source/image khớp, runtime certified, PG17/storage mới loopback namespace không publish; OCR thực/API/lưu/edit/revoke/restore/duplicate/ảnh/XLSX3/openpyxl đều được chạy. Lần proof đầu FAILED do thứ tự hash Path khác Windows/Linux; chuẩn hóa relative POSIX, không bỏ guard, chỉ triển khai khi proof mới PASS.

Benchmark cùng4 poster đầy đủ trước/sau v0.3.2→v0.3.3: Docker tên1/4→2/4/chức vụ3/4→4/4/ngày4/4; Windows tên2/4/chức vụ3/4→4/4/ngày4/4. Sau sửa output và ROI pixels khớp hai OS; leakage0/4, thiếu0/12, REVIEW4/4. CER Docker5,23%→1,31%; mean1,527→1,958s, cgroup peak125,30→137,10MiB. Chỉ tập hiệu chỉnh N4, không p95/FPR hay accuracy toàn hệ thống; hai tên còn cần đối chiếu. Metadata/model SHA/định nghĩa metrics/report nguồn ở [CANDIDATE_RANKING.md](CANDIDATE_RANKING.md).

Deployment `.cache/ranking-deployment-result.json` **SUCCESS**: live0.3.3/image8e771b7e5fdc, health fingerprint6e7a4adabe40 certified, PostgreSQL17.12 Healthy/container/volume không đổi. Backup38 hồ sơ/35 audit/39 file `.cache/deployment-backup-20261121T070843Z-8815af77` restore/migration/rollback boot riêng PASS. Production chỉ GET/SELECT, giữ nguyên mọi fingerprint/SHA, không thêm hồ sơ hoặc audit test. UI LAN máy chủ/crop focus/workflow01–04/assets/Excel3 PASS,0 console/severe runtime errors. Không claim remote/VLAN. Các checkpoint dưới đây là lịch sử.

## v0.3.1 — UI/classification sửa và nghiệm thu production

Baseline180 pytest PASS được chạy lại. Sau sửa186 PASS/0 FAIL/ERROR/SKIP trên private PG17.12 + restore/idempotent migration/rollback boot (`.cache/system-verification-e4590940ee9c480b81e42bd00ce67121`). Lượt trước185 PASS/1 FAIL test child.pid deadline3s, không đổi guard; rerun tuần tự PASS. Edge/Chrome43 frontend PASS mỗi browser,4 viewport/screenshots fixture giả lập. PS5.1 parse/compileall/pip check PASS; còn TestClient warning.

Production SUCCESS report `.cache/deployment-result-20261121-095957-12e56ca4.json`, health v0.3.1/PG17.12 Healthy; app image e23334e0f164, DB/container/volume giữ nguyên. API fake transfer/welcome/lifecycle, Excel3, typed form/workflow01–04/assets version/cache và two-real-image readonly Docker probe PASS. Edge live audit `.cache/workflow-live-after.json` upload y164 thay969, no404/console errors, actual persisted poster đúng3 fields. Không dùng hồ sơ thật để thu hồi/khôi phục; poster thật revoked giữ nguyên.

Backup21 hồ sơ/17 audit/22 file và independent final audit `.cache/workflow-fix-final-audit.json` bảo toàn đầy đủ; thêm2 fake retained revoked, hiện23 hồ sơ/23 audit/11 revoked. Excel3 sheets/12 transfer eligible/0 new vì revoked, phone string/native dates, không Email. Runtime severe errors0. Chưa claim remote/VLAN; OCR dấu poster còn cần manual review. Chi tiết/giới hạn ở [UI_CLASSIFICATION_FIX.md](UI_CLASSIFICATION_FIX.md). Các checkpoint v0.3 dưới đây là lịch sử.

## 2026-11-21 — OCR Workspace v0.3, nghiệm thu thật SUCCESS

Baseline chạy lại141 PASS private PostgreSQL18, không mặc định kết quả cũ. Sau nâng cấp180 PASS/0 FAIL/ERROR/SKIP trên PostgreSQL17.12 Docker test riêng, restore/migration2/idempotence/lifecycle/storage/API; private report `.cache/system-verification-0c9fd29505f64bf39233e313954d4b18`. Rollback image boot thật với đủ18 hồ sơ/ảnh trên bản sao, actual UID/GID/startup/ENV/provenance guard PASS. Không bypass null/empty User.

Edge157 và Chrome157:31 frontend tests PASS mỗi browser, gồm upload/drop/Ctrl+V, ngày/TSV, native modal, revoke/restore, typed form/filter/statistics, viewer và4 viewport. Browser thật/API mock, không gọi đó là PostgreSQL integration. PS5.1 parse/pip check/compileall PASS; một lượt pytest trực tiếp gặp TEMP ACL21 setup errors, rerun basetemp workspace68 PASS. TestClient deprecation warning còn tồn tại.

Benchmark không DB: ảnh Điều chuyển thật Data/anh.jpg phân loại đúng/parser trước-sau bằng nhau/6 trường đối chiếu ảnh đúng riêng mẫu, ~1.94s/~164MiB sampled. Poster local giả lập NEW_EMPLOYEE ~0.46s/~112MiB, tên/ngày đúng nhưng chức vụ OCR sai → REVIEW. Chưa có poster thật hoặc corpus ground truth/CER/WER/accuracy. RAM working set Python+children Windows, interval50ms; không phải peak tuyệt đối.

Deployment `.cache/deployment-result-20261121-091616-f9dbc133.json` **SUCCESS**, app image `sha256:6f3918397d8d729c0955c2b7e5071177f59786d03f2d2daac9048400ee8b75d8`, health LAN v0.3.0, PostgreSQL17.12 Healthy/container/volume không đổi. OpenAPI classify/revoke/restore/statistics; real API fake transfer + real LAN browser fake lifecycle + real welcome OCR/type/name/date/edit/XLSX PASS. Không sửa hồ sơ personnel thật. Linux OCR khác Windows; sửa chức vụ fixture trước xuất, không claim engine exact match tất cả.

Backup mới18 hồ sơ/19 file/10 audit tại `.cache/deployment-backup-20261121T020157Z-566e9d54`, restore/migrate PG17 riêng PASS. Audit độc lập `.cache/workspace-final-audit-20261121.json` PASS: toàn bộ business fields/JSON/SHA/timestamps/audit cũ và file cũ giữ fingerprint. Thêm2 fake retained revoked; hiện20 hồ sơ/16 audit/8 revoked. XLSX3 sheet đúng thứ tự/7+4 cột/native dates/phone string,12 hàng Điều chuyển eligible và0 nhân viên mới vì fake đã thu hồi. Runtime severe lines0 ở kiểm tra cuối. Không claim máy khác/VLAN; chưa auth/HTTPS.

Chi tiết kiến trúc/schema/Excel/vận hành/giới hạn và rollback ở [OCR_WORKSPACE.md](OCR_WORKSPACE.md). Các mục18/11 bên dưới là lịch sử, READY cũ không được dùng lại.

## 2026-11-18 ? Docker LAN ?? nghi?m thu th?c t?

**141 pytest PASS/0 FAIL/ERROR/SKIP** tr?n PostgreSQL17.12 ri?ng, artifact .cache/system-verification-7d94b90fbdf648faa610230eabd97d80/;1 Starlette TestClient/httpx deprecation warning. Restore/migration idempotent v? rollback image boot v?i17 h? s?/?nh hash PASS, test containers d?ng/volume gi?. Deployment th?c SUCCESS (.cache/deployment-result-20261118-143052-39a55b58.json), API + Edge157 LAN th?t v? TSV/XLSX acceptance PASS;17 h? s?/18 file c? nguy?n fingerprint/hash, th?m1 fake gi? revoked. Source4 hash kh?p container, DB container/volume kh?ng ??i/Healthy. C?c checkpoint d??i l? l?ch s?; xem [ROLLBACK_READINESS.md](ROLLBACK_READINESS.md).


## Mới nhất — instrument verification, chờ Docker metadata thật

Baseline103 PASS được chạy lại; sau thêm inspector read-only/redaction và wrong-label/commit-ID tests, lượt cuối **107 PASS/0 FAIL/0 ERROR/0 SKIP**, gồm16 PowerShell5.1/mock-Docker tests. Artifact .cache/system-verification-7bfe1b2ee39949a991a682e201f55270/, PostgreSQL18.6 riêng port63345, server đã dừng/không xóa DB. Có lượt test trung gian12PASS/2FAIL do harness serialize call arrays, đã sửa serializer và giữ assertions; đây không phải lỗi Docker thật.

Thêm Get-RollbackCommitVerification/báo cáo predicate trước throw, giữ nguyên guard; chưa thay so sánh config để đoán nguyên nhân. Lần operator thất bại ở dòng118 cũ chưa đọc được do ACL/Docker sandbox, chưa có sanitized report nên **chưa kết luận root cause**, chưa tạo/verify Docker rollback thật hoặc deploy app. inspect_rollback.ps1 PS5 syntax PASS, tests chứng minh default không commit/rebuild và không lộ ENV sentinel.17 file storage hash nguyên vẹn; app/Compose/schema/production DB không thay đổi. Bước operator chỉ-inspect ở [DEPLOYMENT_VERIFICATION.md](DEPLOYMENT_VERIFICATION.md).

## Mới nhất — sửa rollback image guard, không chạy production deployment

**103 pytest PASS/0 FAIL/0 ERROR/0 SKIP**, PostgreSQL18.6 riêng, port59207, server test dừng/không xóa DB. Artifact .cache/system-verification-2eb0353a23694d30be894e9b392d47d7/. Thêm12 test actual Windows PowerShell5.1.26100.9818 với mock Docker, lấy đoạn gate/save metadata/build từ script operator thật: tag ID/reference thành công, image missing/moved, tag fail/tag mismatch fallback commit, commit fail/uninspectable/wrong Cmd/wrong Env, source stopped/tag conflict. Mọi failure dừng trước compose up/before.json, không lộ fake Env secret. Đây là tests guard, **không phải real Docker commit/rebuild**; PostgreSQL17.12 baseline91 PASS bên dưới vẫn giữ nguyên.

Helper/deploy PowerShell parse PASS; ACL test trên thư mục test mới có3 rules và inheritance protected. Standalone12 tests PASS kèm warning cache .pytest_cache bị Access denied; lượt full dùng PYTEST_ADDOPTS cache_dir trong .cache và không đổi quyền cache cũ. Health app live200;17 storage files giữ hash backup. Không thao tác Docker production, database/volumes/ảnh hoặc chạy lại browser feature test trong nhiệm vụ sửa. Source application/schema/Compose giữ nguyên. Cơ chế và giới hạn bảo mật image commit ở [REVOCATION.md](REVOCATION.md#rollback-image-được-xác-minh-trước-rebuild).

## PostgreSQL17 đã PASS — chờ rollout app

Operator chạy verifier ngoài sandbox; agent kiểm actual manifest + summary + JUnit tại .cache/system-verification-7b2589e3d9024a92a69940838bdaae7d/: **PostgreSQL17.12 restore/migration/idempotence PASS, 16 ảnh nguyên byte, 91 pytest PASS/0 FAIL/0 ERROR/0 SKIP**, test container dừng/volume giữ. Backup_complete=true; source16 bản ghi vẫn khớp fingerprint. Lỗi native18.6 dưới đây là lịch sử, không phải trạng thái restore17 hiện tại. check_deployment.py --phase before PASS; scripts rollout/browser syntax đạt, **chưa quan sát app mới hoặc UI LAN sau rollout**.

## Lịch sử pre-deploy — dừng khi native restore lỗi

Đã xác nhận SQL chỉ đọc DB live PostgreSQL **17.12**, 16 documents/schema cũ; health localhost HTTP200. Tạo database.dump 13.878 byte + storage backup 17 file/11.224.457 byte trên host; dump hash/TOC và hash ảnh host/backup/16 ảnh API PASS. **Restore archive vào native18.6 riêng FAIL: unrecognized parameter pg_attver**. Backup chưa được chứng minh restore trên17; Docker CLI/pipe Access denied nên chưa chạy migration17 riêng, compose inspect/build hoặc deploy. Production fingerprint/schema/ảnh giữ nguyên, private restore server đã dừng. Chi tiết và lệnh kiểm chứng riêng ở [DEPLOYMENT_VERIFICATION.md](DEPLOYMENT_VERIFICATION.md).

Sau sửa test harness cho port mapping, scripts/verify_system.py chạy lại **91 PASS/0 FAIL/0 ERROR/0 SKIP** trên PostgreSQL18.6 riêng; artifact .cache/system-verification-352aa0d28fe848d9a8bd45c6653a6970/, port59963, server dừng, không xóa database. Hai script backup/PG17 py_compile PASS; preflight script PG17 bị chặn đúng trước tạo container khi không có CLI. Không gọi đó là migration17 PASS. Browser26/26 bên dưới là lịch sử/API mock, chưa chạy trên deployment mới; không thu hồi thử hồ sơ thật.

## Mới nhất — Thu hồi/khôi phục prototype nội bộ (2026-11-18)

Baseline source trước sửa được chạy lại bằng scripts/verify_system.py: **67 PASS, 0 FAIL/ERROR/SKIP**. Sau triển khai: lượt đầu 89 PASS; lượt cuối **91 PASS, 0 FAIL, 0 ERROR, 0 SKIP** trên PostgreSQL **18.6** riêng, Python **3.12.14**, pip check đạt. Không dùng DB/container production để test; không DROP/reset/xóa volumes hoặc dữ liệu cũ.

| Nhóm pytest hiện tại | PASS |
|---|---:|
| Parser và SĐT | 46 |
| OCR unit | 2 |
| Excel/storage unit | 7 |
| Codex CLI | 2 |
| PostgreSQL/API/OCR/storage/lifecycle/migration integration | 34 |
| **Tổng** | **91** |

24 ca integration mới (kể cả parameterized) kiểm: revoke, reason bắt buộc/validation, không tồn tại, lặp/409, cùng nguồn/header/403, không tin actor client, state/count mặc định, XLSX active 7 cột/phone chuỗi/date, khóa PATCH, restore, duplicate revoked không chạy OCR/khôi phục, nguyên byte ảnh/SHA/JSON/status, transaction rollback revoke/restore, commit rồi refresh lỗi, concurrent revoke chỉ một event, migration legacy có dữ liệu/idempotence và rollback DDL. Không có test quyền người dùng/RBAC vì người dùng yêu cầu prototype chưa auth; 403 kiểm cùng nguồn không thay thế authorization.

Migration version 1 chỉ cộng nullable columns và tạo bảng audit/version, chạy trong transaction với advisory lock/timeout. Cả baseline và hai lượt sau sửa tạo cluster/database mới dưới .cache, dừng đúng server test và giữ dữ liệu test. Source không dùng SQLite thay PostgreSQL hoặc mock để tuyên bố DB PASS. Một số failure paths chủ động inject exception; các test vòng đời dùng fixture OCR giả lập đã gắn nhãn rõ, các integration OCR thật cũ vẫn chạy trong suite.

| Browser/API mock | Kết quả cuối |
|---|---|
| Edge 157.0.4341.60 | **26 PASS, 0 FAIL/SKIP**, 21.938s |
| Chrome 157.0.8103.79 | **26 PASS, 0 FAIL/SKIP**, 21.861s |

9 bài browser mới: xác nhận/lý do/Hủy/Escape/focus, revoke chi tiết/read-only/ảnh, filter/restore/audit, Copy All không gồm revoked/7 cột/count, duplicate revoked, thông báo lỗi/giữ reason, server vừa revoke trước Copy, chống submit lặp và dialog 320px, PATCH stale 409 chuyển read-only. Giữ các ca upload/kéo thả/Ctrl+V, preview/accessibility và TSV cũ. Có lượt trung gian **19 PASS/4 FAIL** khi assertion clipboard cũ chưa chờ server-read mới; đã sửa chờ điều kiện thực và focus sau async (không bỏ assertion). Lượt 23/23 PASS trước thêm ba ca mới, cuối 26/26 ở cả browser. Chạy tuần tự qua Playwright bundled/NODE_PATH, không cài dependency runtime mới.

**Docker thực tế:** localhost:8001 health HTTP 200, DB ok/OCR ready; OpenAPI deployment hiện tại **chưa có /revoke**. Docker Desktop/backend đang chạy; Docker CLI không ở PATH/đường dẫn per-user bị giới hạn quyền. Đã review Dockerfile/Compose: COPY app/static bao gồm migration, PostgreSQL 17/volume/bind storage/DB localhost giữ nguyên. **Chưa chạy compose config/build/inspect/recreate/migration production hoặc integration trên PostgreSQL 17.** Không gọi suite PostgreSQL 18 là test Docker 17. Hướng dẫn rollout sau backup ở [REVOCATION.md](REVOCATION.md).

CLI modern-web-guidance offline ENOTCACHED, online EACCES; đã đọc skill, tra cứu hướng dẫn chính thức/MDN cho modal, chưa retrieve CLI thành công. Node ban đầu thiếu resolution playwright; dùng NODE_PATH bundled đã có. Không có thay đổi credentials/.env/firewall/source OCR/parser/Excel generator/Compose/volumes; không chạy ảnh nhân sự thật trong giai đoạn này. Không tuyên bố accuracy từ các bài lifecycle.

Artifact riêng tư (không đưa Git): baseline `.cache/system-verification-50a8dc9fbc4e4785b8e474ab645b90af/`; lượt đầu `.cache/system-verification-991ce8b9846841eea7cce60aaedc01c9/`; cuối `.cache/system-verification-7e70219eb5724a5eb13919e67eb0ecbd/` chứa summary.json/pytest.xml/logs. Summary cuối ghi port 55303, production_access=false, database_deleted=false, private_server_stopped=true.

Các phần dưới là kết quả lịch sử ngày 17, không phải tổng test/code mới nhất.

## Lịch sử — Điều 1/SĐT và ảnh thật (2026-11-17)

**Baseline đã chạy lại trước sửa: 27 PASS. Kết quả cuối: 67 PASS, 0 FAIL, 0 ERROR, 0 SKIP**, cộng bài ảnh thật opt-in PASS. Browser Edge 157.0.4341.60 và Chrome 157.0.8103.79: **17/17 PASS mỗi browser**.

| Nhóm pytest hiện tại | PASS |
|---|---:|
| Parser/regression cũ | 12 |
| Nhãn/định dạng/phạm vi SĐT, Unicode, null và uncertainty | 34 |
| OCR word order/offsets và tương thích tuple | 2 |
| Excel/storage, gồm openpyxl roundtrip | 7 |
| Codex CLI | 2 |
| PostgreSQL/API/OCR/storage tích hợp | 10 |
| **Tổng** | **67** |

### Thay đổi và regression

- 32 ca SĐT ban đầu: 17 PASS/15 FAIL trước implementation; đã sửa lỗi nhận số thiếu, footer, null, nhiều số, mất mốc do sai dấu, Email lọt vào văn bản nghiệp vụ. Thêm hai ca wrap/reference thành 34 ca SĐT, tất cả PASS.
- Chỉ trích 6 field thuộc Điều 1; nhận SĐT/SDT, Số điện thoại, Điện thoại, Phone, Tel; cùng dòng/dòng kế, phân cách space/dot/dash, +84 và dạng landline. Không pad/sửa chữ số hoặc lấy số ở Điều 2/3/footer.
- Trường không có là null trong parser/API/snapshot. Giữ chuỗi rỗng trong cột text NOT NULL qua adapter và DATE cho ngày; PATCH chấp nhận null. Không đổi db.py/schema, không migration, không sửa dữ liệu production.
- Model nghiệp vụ hiện không có Email. Allowlist 6 field, reject field Email khi PATCH, lọc địa chỉ Email khỏi OCR text lưu/hiển thị và response text cũ, bỏ Email khỏi dữ liệu bảng. Ảnh gốc giữ nguyên byte theo yêu cầu; raw OCR chẩn đoán đầy đủ chỉ ở .cache.
- Chọn PSM 3 cho toàn trang sau khi so sánh PSM 6/3/4 trên ảnh thật. Giữ pixel thay vì ép contrast; word offsets/boxes nội bộ theo page/block/paragraph/line, không trộn các cột bằng sort y/x toàn trang. ocr_image vẫn giữ tuple text/confidence; API dùng ocr_image_details.
- SĐT có token confidence dưới 60 được REVIEW. Đây là heuristic bảo thủ chưa hiệu chỉnh trên tập lớn, không phải xác suất đúng.
- Thêm openpyxl>=3.1,<4 ở requirements-dev.txt; đã xác minh 3.1.5 và pip check đạt. Runtime xuất XLSX vẫn dùng stdlib; bổ sung Normal style hợp chuẩn, không còn cảnh báo thiếu default style khi đọc.
- Test frontend xác nhận 6 ô nhập, không Email, TSV đúng 7 cột, giữ ô trống và chuỗi điện thoại bắt đầu 0, không có tab/newline nội bộ làm lệch bảng. Kéo thả, Ctrl+V thật, preview và keyboard đều PASS trên hai browser. Chưa tự động hóa thao tác dán vào Excel desktop; cột nhận TSV cần định dạng Text nếu Excel tự ép kiểu. XLSX đã xác nhận ô SĐT kiểu string bằng openpyxl.

### Kiểm chứng ảnh thật

Ảnh đầu vào `Data/anh.jpg` tồn tại, 1844 × 2595 pixel; đã xem trực tiếp để lập ground truth riêng sáu field. Không dùng ảnh giả lập thay bài này và không đưa tên/SĐT/raw OCR vào docs version control.

| Field | Verdict đối chiếu ảnh |
|---|---|
| ho_ten | CORRECT |
| chuc_vu | CORRECT |
| so_dien_thoai | CORRECT |
| cong_trinh_hien_tai | CORRECT |
| cong_trinh_dieu_chuyen | CORRECT |
| ngay_dieu_chuyen | CORRECT |

- Tesseract thật vie+eng, OEM 1/PSM 3: OCR 1.760s, mean confidence 93.5, parse SUCCESS/không warning trên bài này. Không đoán hoặc sửa dấu trong tên; chuẩn hóa dash em → en trong field công trình.
- Raw OCR toàn trang đã in để kiểm tra, raw/Điều 1/JSON được lưu riêng. Phần Điều 1 giữ SĐT phía sau ngày và kết thúc trước Điều 2; Email không đi vào text nghiệp vụ.
- FastAPI upload ảnh thật → PostgreSQL test → đọc lại nguyên byte/SHA-256/UUID/JSONB/DATE PASS; upload lại trả duplicate cùng ID, không có BLOB/base64 trong DB.
- Export ảnh thật lấy đúng 7 cột theo thứ tự yêu cầu, đọc bằng openpyxl: SĐT kiểu string giữ số 0, ngày dd/mm/yyyy, không Email; source image hash không đổi.
- Đối chiếu một ground truth Điều 1 (NFC + compact khoảng trắng, không bỏ dấu): CER trước 8/252 = 3.17%, sau 3/252 = 1.19%; WER trước 8/54 = 14.81%, sau 3/54 = 5.56%. Field match trước 4/6, sau 6/6. Các lỗi còn lại gồm nhãn SDT và kiểu dash. Đây là số đo **một ảnh**, không phải accuracy trên tài liệu thực nói chung.
- Có so sánh preprocessing cũ + PSM 3: cũng 6/6 field trên ảnh này; không có bằng chứng để ép contrast như giải pháp chung.

### Artifact và cách chạy

```powershell
.\.venv\Scripts\python.exe scripts/verify_system.py
.\.venv\Scripts\python.exe scripts/verify_system.py --real-image Data/anh.jpg --ground-truth .cache/real-image-phone/ground-truth.json
```

Runner tạo DB/cluster riêng và kiểm tra data_directory trước write. Kết quả cuối: `.cache/system-verification-3872463ae2be4305993b11132081b18c/` chứa summary.json, pytest.xml và real-image/report.json, raw-ocr.txt, article1.txt, result.xlsx. Server test 61695 đã dừng; DB test được giữ, không DROP/TRUNCATE/reset hoặc sửa production. Dịch vụ 5432 chỉ thăm dò readiness, vẫn chạy. Ground truth và Data/ đều ngoài Git nhờ ignore.

### Giới hạn còn lại

Chưa benchmark tập lớn/ảnh nghiêng, mờ hoặc nhiều cột phức tạp; chưa hiệu chỉnh ngưỡng confidence hoặc tự OCR lại. Parser xác thực hình dạng số, không xác minh số thuê bao thực sự đang hoạt động. Concurrency/commit acknowledgement ambiguity, đối soát orphan, migration/PostgreSQL 17 và resume history CLI vẫn chưa kiểm chứng trong giai đoạn này.

---

## Lịch sử giai đoạn kiểm chứng 27 bài

Phần dưới được giữ nguyên làm lịch sử; các trạng thái “không dùng ảnh Data” và “27 bài” chỉ áp dụng giai đoạn đó.

Trạng thái cuối: **27 PASS, 0 FAIL, 0 ERROR, 0 SKIP**. Đây là kết quả pytest thực, không suy từ review source hoặc kết quả mock frontend.

## Phạm vi và môi trường

- Python project: `.venv`, Python 3.12.14. `pip check`: No broken requirements found.
- Versions đã đọc: pytest 9.2.0, FastAPI 0.163.1, SQLAlchemy 2.0.58, psycopg 3.3.9, Pillow 12.3.0, pytesseract 0.3.13, httpx 0.28.1.
- PostgreSQL 18.6 native Windows; Tesseract 5.4.0 có vie/eng; Codex CLI 0.169.0.
- Sandbox chặn pip/PyPI với WinError 10013. Sau khi trao đổi việc cài dependency từ PowerShell bên ngoài, các gói đã có trong .venv và được kiểm tra lại trước khi chạy.
- Python 3.15 ở C:/Python315 thiếu stdlib/encodings: không dùng. Không sửa Python hệ thống hoặc runtime bundled.

## Bảo vệ dữ liệu

[Runner](../scripts/verify_system.py) tạo cluster và DB mới dưới `.cache`, dùng localhost/cổng tự chọn, credential test sinh ngẫu nhiên và ảnh giả lập. Trước khi tạo DB, kiểm tra cổng và data_directory thuộc đúng cluster vừa khởi động; trước khi startup FastAPI, integration fixture kiểm tra DB test khởi đầu rỗng và marker/tên test khớp.

Không dùng .env hoặc database người dùng làm fallback. Không DROP/TRUNCATE/reset/xóa database. Cluster test đã dừng, dữ liệu test vẫn giữ ở .cache. Dịch vụ PostgreSQL hiện hữu tại 5432 chỉ được pg_isready thăm dò và vẫn chạy; chưa thực hiện kết nối xác thực/SQL vào production. `.env` không được tạo hoặc sửa; storage/images hiện hữu chỉ có placeholder.

Không dùng ảnh ở Data/ hoặc hồ sơ nhân sự thực. Nội dung OCR/ảnh giả lập và logs nằm trong artifact private bị Git ignore; báo cáo này chỉ ghi metadata và kết quả tổng hợp.

## Kết quả theo bài/nhóm

| Nhóm/bài | Kết quả | Bằng chứng và giới hạn |
|---|---|---|
| 8 test parser đã có | 8 PASS | Điều 1, loại Điều 2/3, thiếu điều, ngày, điện thoại và biến thể OCR. |
| test_missing_article_2_stops_before_article_3_and_warns | PASS | Vùng cắt đúng, có cảnh báo thiếu Điều 2. |
| test_missing_article_2_requires_review_even_with_complete_fields | PASS | Field đầy đủ vẫn REVIEW khi thiếu Điều 2. |
| test_missing_article_2_never_fills_fields_from_article_3 | PASS | Không điền các field thiếu từ Điều 3. |
| test_article_2_before_article_1_is_not_its_end_boundary | PASS | Điều 2 xuất hiện trước Điều 1 không được coi là ranh giới kết thúc hợp lệ. |
| 4 test Excel/storage đã có | 4 PASS | XLSX giữ số 0, XML/formula escaping, ảnh hợp lệ và từ chối dữ liệu giả ảnh. |
| test_codex_explicit_state_avoids_home_directory_error | PASS | CLI thật, state riêng, không có lỗi home/Access denied. |
| test_codex_app_server_discovers_project_skills | PASS | initialize + skills/list thật, đủ 5 skill project, không lỗi metadata. |
| test_real_postgresql_and_tesseract_health | PASS | Health API với PostgreSQL thật và vie engine sẵn sàng. |
| test_real_ocr_original_file_and_database_roundtrip | PASS | FastAPI → Tesseract thật → KIE → file/DB; đọc lại nguyên byte ảnh, SHA-256, UUID, JSONB, confidence và field mong đợi của fixture giả lập. |
| test_duplicate_sha256_returns_same_record | PASS | Upload lặp tuần tự trả cùng UUID, chỉ một bản ghi cùng hash. Chưa kiểm concurrency. |
| test_update_and_export_seven_columns_keep_phone_as_text | PASS | PATCH/đọc lại/VERIFIED và XLSX đúng 7 cột, điện thoại text, định dạng ngày. |
| test_invalid_upload_writes_neither_record_nor_image | PASS | HTTP 422, số bản ghi và file không tăng. |
| test_ocr_exception_keeps_original_and_review_record | PASS | Chủ động gây lỗi OCR; DB và storage thật vẫn giữ ảnh/bản ghi REVIEW. Không phải test độ chính xác engine. |
| test_transaction_rollback_keeps_original_for_retry | PASS | INSERT/flush PostgreSQL thật rồi gây lỗi trước commit; rollback không để bản ghi, giữ ảnh và retry thành công. |
| test_health_reports_real_connection_failure | PASS | Engine thật nối tới cổng không có server; API health trả 503. |
| test_post_commit_refresh_failure_preserves_committed_original | PASS | Commit thật rồi gây lỗi refresh; bản ghi/ảnh còn nguyên và retry nhận duplicate cùng UUID. |

Tổng: 12 parser + 4 Excel/storage + 2 CLI + 9 integration = **27 bài**. Suite cuối có thời gian 5.841s theo JUnit, chưa tính initdb/shutdown. Không chạy lại các test frontend Node trong giai đoạn này; kết quả Edge/Chrome trước đó được giữ dưới dạng lịch sử trong handoff.

## Các FAIL đã tái hiện và sửa

1. Trước sửa parser, bốn regression mới có 3 FAIL và 1 PASS: thiếu cảnh báo/REVIEW khi có Điều 3 nhưng thiếu Điều 2. Sửa hẹp trong isolate_article_1, giữ contract field hiện tại.
2. Lượt mở rộng có 26 PASS/1 FAIL: refresh lỗi sau commit khiến ảnh đã được bản ghi tham chiếu bị xóa, GET ảnh trả 404. Sửa app/main.py để giữ ảnh khi DB/response lỗi; retry theo SHA-256 và đối soát orphan thay vì xóa mù.
3. Lượt cuối sau sửa: 27 PASS, không còn FAIL/ERROR/SKIP.

Giữ ảnh khi DB lỗi có thể để lại file orphan; chưa triển khai cleanup tự động. Lỗi mất acknowledgement commit và upload đồng thời vẫn cần kiểm thử mở rộng, không tuyên bố mọi failure mode đã được bao phủ.

## CLI home: đã xử lý đến đâu

Lệnh Codex mặc định trong sandbox không tìm được home. Chỉ định state người dùng hiện hữu bỏ được lỗi home nhưng gặp Access denied khi CLI ghi thư mục tạm/state. Không đổi ACL, profile hoặc credentials.

[Wrapper](../scripts/codex-project.ps1) truyền CODEX_HOME đúng vai trò cấu hình cho process và phục hồi giá trị sau khi chạy. Với state chẩn đoán riêng ở thư mục được phép ghi, version và app-server skills/list đã PASS. Cách dùng CODEX_HOME đối chiếu [tài liệu OpenAI](https://learn.chatgpt.com/docs/config-file/environment-variables).

```powershell
New-Item -ItemType Directory -Path .cache/codex-verification-home -Force | Out-Null
.\scripts\codex-project.ps1 -StateDirectory .cache/codex-verification-home --version
```

State này không chứa auth/history cũ. Resume phiên người dùng với state gốc ngoài sandbox chưa kiểm chứng; không báo lỗi Windows/profile đã được sửa toàn máy.

## Chạy lại và bằng chứng

```powershell
cd D:\OCR_Quyet_Dinh
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/verify_system.py
```

Lượt cuối: `.cache/system-verification-70186eef37ba4ff38797e527fe47d1b7/summary.json` và `pytest.xml`; cổng test 52948 đã dừng. Lượt FAIL sau commit: `.cache/system-verification-7165a86bf6794b6c908aa2723ced2bd4/`. Lượt 26 bài ban đầu: `.cache/system-verification-0a493a1a7984439ba57518c8f7ca845c/`.

`pytest -q` trực tiếp không có marker/URL test sẽ skip integration; dùng runner để tái hiện đủ 27 bài. Không sửa DATABASE_URL production để chạy integration.

## Chưa kiểm chứng

- Production login/queries và dữ liệu production: cố ý không truy cập.
- Concurrent duplicate, commit acknowledgement ambiguity, quy trình đối soát orphan, giới hạn VARCHAR/PATCH, migrations/Alembic, PostgreSQL 17/Docker Compose.
- Accuracy OCR trên tài liệu thực đa dạng, CER/WER/F1, ảnh mờ/nghiêng/nhiều cột; một fixture giả lập không đủ để công bố accuracy.
- Resume lịch sử Codex cũ, authentication/model calls và eval workflow riêng của từng skill.
- Workspace vẫn chưa là Git repository; không có commit/branch để báo.
