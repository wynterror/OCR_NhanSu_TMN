# Session handoff — OCR Quyết định điều chuyển nhân sự

## Checkpoint mới nhất — 2026-12-12, v0.6.10 Phase 1 Đọc lại thông tin còn thiếu `DEPLOYMENT SUCCESS`

- LAN chạy image `766a4e579cb3` (v0.6.10), migration 12. Rollout `.cache/rollout-20261212-144619-692203aa`;
  rollback image `ocr-quyet-dinh:before-revocation-20261212-144619-692203aa` (về v0.6.9, đã kiểm boot trên DB migration 12). Backup
  `.cache/deployment-backup-20261212T073627Z-b7c97471`; READY `.cache/deployment-readiness-20261212-144224-a26e0fca.json`.
- Kiểm chứng: `verify_system.py` 496/0; frontend 87/87 Edge + Chrome; e2e PG17 cô lập `.cache/v0610-reread/e2e_qa.py`
  PASS (21 hồ sơ lịch sử, 104 đề xuất: 7 khớp 3 lượt đọc, 43 theo nhãn, 54 cần đối chiếu; trên hồ sơ có nhãn 54 đúng,
  0 sai ở mức tin cậy cao, 16 sai đều "cần đối chiếu"; áp dụng 21 trường được chọn: 18 chờ kiểm tra, 3 ghi trực
  tiếp; preview không ghi DB; Excel/snapshot/dấu xuất không đổi; 409 cho preview cũ và hai người duyệt; trường
  bảo vệ bị từ chối); export QA PASS; browser acceptance PASS, 0 lỗi console; proof `.cache/v0610-candidate-proof.json`.
- Production sau triển khai: fingerprint trước = sau (75 hồ sơ, 49 dấu xuất, lifecycle 1 do người dùng thu hồi
  trước triển khai); 0 sự kiện bổ sung, 0 hồ sơ có bổ sung — không backfill tự động.
- Kế tiếp (người dùng đã định hướng): nghiên cứu OCR chữ nghệ thuật (ONNX hoặc Tesseract fine-tuning), chỉ tích
  hợp khi có benchmark độc lập. Repository GitHub vẫn PUBLIC: không đưa dữ liệu nhân sự mới lên.

## Checkpoint trước — 2026-12-12, v0.6.9 Nhân viên mới `DEPLOYMENT SUCCESS`

- LAN chạy image `39403b026829` (v0.6.9), migration 11. Rollout `.cache/rollout-20261212-112217-420cb174`;
  rollback image `ocr-quyet-dinh:before-revocation-20261212-112217-420cb174` (về v0.6.8). Backup `.cache/deployment-backup-20261212T040910Z-74e0caf4`; READY
  `.cache/deployment-readiness-20261212-111747-79351bd2.json`.
- Kiểm chứng: `verify_system.py` 487/0; frontend 83/83 Edge + Chrome; e2e PG17 cô lập `.cache/v069-employee/e2e_qa.py`
  111/111 (lần đầu dừng do lỗi kết nối Docker 10060, chạy lại PASS); export QA 37 PASS (cũng một lần 10060 rồi
  PASS); browser acceptance PASS, 0 lỗi console; candidate proof `.cache/v069-candidate-proof.json`.
- Benchmark 31 poster (`.cache/v069-employee/score.py`): chỉ 4 hồ sơ đổi kết quả; kinh nghiệm dev 1/5 → 4/5;
  0 trường sai tự chấp nhận; median 3,32 → 3,24 s, p95 3,91 → 3,94 s, RAM 60 → 63,5 MiB. Không có holdout độc
  lập cho bố cục chữ thư pháp/câu văn (cả 4 poster đã dùng khi phát triển); tập nghiệm thu v0.6.8 không đổi.
- Fingerprint trước = sau (75 hồ sơ, 49 dấu xuất, 1 lần xuất, audit 0/18/31).
- Lưu ý môi trường: container `meeting_room-zalo-poller-1` (dự án khác) khởi động lại liên tục trên cùng Docker.
- Repository GitHub `wynterror/OCR_NhanSu_TMN` hiện PUBLIC theo quyết định của người dùng (2026-12-12, "public luôn").
  Đã push `53a5ba0` (chỉ code/test/tài liệu, đã quét không có mật khẩu, khóa hay tên/SĐT thật). Archive
  `backup/v0.6.8/*.gpg` (dữ liệu nhân sự mã hóa AES-256) công khai cùng repository; an toàn chỉ khi file khóa
  ngoài Git không bị lộ. Không push dữ liệu nhân sự mới lên repository này khi còn PUBLIC.

## Checkpoint trước — 2026-12-12, sao lưu Git mã hóa + tách mật khẩu (không triển khai)

- Production không đổi (v0.6.8, image `0effecadb47d`). Repository: `https://github.com/wynterror/OCR_NhanSu_TMN`
  (PRIVATE, người dùng chuyển 2026-12-12; API ẩn danh trả 404). Nhánh `main`, commit release `6460f65`, push thường.
- Archive mã hóa lưu như file Git thường (tài khoản hết ngân sách Git LFS; mỗi file < 100 MB, GitHub chỉ cảnh báo
  file 63 MB > 50 MB). Bản sao lưu sau này nên cân nhắc nơi lưu riêng để repository không phình to.
- Xác minh từ bản clone GitHub: commit khớp, `sha256sum -c` PASS, giải mã đúng, dump + 73/73 ảnh khớp SHA-256,
  khôi phục PostgreSQL 17 cô lập 0 lỗi. Không tạo tag `v0.6.8` vì `app/db.py` khác image đang chạy một dòng.
- `docker-compose.yml` giờ BẮT BUỘC `.env` có `POSTGRES_PASSWORD`; `.env` cục bộ đã tạo (Git bỏ qua), giá trị
  giống trước. Thiếu `.env` thì `docker compose` dừng với thông báo rõ. Không ghi giá trị vào tài liệu/log.
- Khóa giải mã archive: file `ocr-workspace-v0.6.8-backup.key` trong thư mục `OCR_Workspace_Secrets` của tài
  khoản người dùng, ngoài repository; cần thêm bản sao an toàn. Quy trình: `docs/BACKUP_RESTORE.md`.
- Source `app/db.py` trong Git khác image v0.6.8 đang chạy đúng một dòng (chuỗi kết nối dự phòng không còn
  mật khẩu; production luôn đặt `DATABASE_URL`). Lần triển khai kế tiếp sẽ đồng bộ.
- Đã kiểm: khôi phục từ bản clone (checksum, giải mã, dump, 73/73 ảnh, PG17 cô lập 0 lỗi).
- Còn mở: đổi mật khẩu database production (đợt riêng, cần duyệt).

## Checkpoint trước — 2026-12-12, v0.6.8 Nhân viên mới `DEPLOYMENT SUCCESS`

- Người dùng duyệt "Triển khai v0.6.8". LAN chạy image `0effecadb47d` (v0.6.8), migration 11 (không migration mới).
  Rollout `.cache/rollout-20261212-091138-4cc2fd60`; rollback image
  `ocr-quyet-dinh:before-revocation-20261212-091138-4cc2fd60` (về v0.6.7). Hậu kiểm chỉ đọc PASS, Excel live
  8/9/11/9, fingerprint trước = sau (72 hồ sơ, 49 dấu xuất, 1 lần xuất, audit 0/18/31), log 0 lỗi.
- Audit (chỉ đọc): 2/3 hồ sơ báo lỗi là thiếu dữ liệu lịch sử (v3, trước v0.6.6); 1/3 là lỗi extractor hiện
  hành (mảnh nhiễu nối vào "Công tác tại") — đã sửa. Chi tiết riêng tư: `.cache/v068-employee/`.
- Benchmark 30 poster (`.cache/v068-employee/score.py`): chỉ 1 hồ sơ đổi kết quả (ca lỗi); trường sai tự chấp nhận
  1 → 0; tên không đổi; median 3,30 → 3,56 s, p95 5,22 → 4,56 s; RAM ~60 MiB. Holdout 6 ảnh của phiên này KHÔNG
  còn độc lập (đã dùng để quyết định luật 3 pipeline); tập nghiệm thu mới 6 ảnh gán nhãn trước thay đổi.
- Kiểm chứng: `verify_system.py` 483/0; frontend 81/81 Edge + Chrome; e2e PG17 cô lập `.cache/v068-employee/e2e_qa.py`
  100/100 (gồm thử bổ sung tiểu sử lịch sử trên bản sao: chỉ trường trống, giữ VERIFIED/cấp bậc/EXPORTED/snapshot,
  409, 0 grade event); export QA PASS; browser acceptance PASS, 0 lỗi console; candidate proof
  `.cache/v068-candidate-proof.json`.
- Backup `.cache/deployment-backup-20261212T015327Z-0d525004` (72); READY
  `.cache/deployment-readiness-20261212-090421-4e2906c4.json`; rollback tag
  `ocr-quyet-dinh:before-revocation-readiness-20261212-090208-00b04e2c`.
- Dữ liệu cần người dùng đối chiếu (không tự sửa): 8/13 hồ sơ VERIFIED đã gán nhãn có họ tên lưu khác ảnh gốc,
  cả 8 đã xuất trong lần xuất 11/12 13:30. Danh sách riêng: `.cache/v068-employee/name_review_list.private.json`.
- Chờ quyết định: (1) đợt bổ sung tiểu sử cho 21 hồ sơ lịch sử (preview riêng tư trong báo
  cáo e2e) — cần phê duyệt riêng; (2) đối chiếu họ tên các hồ sơ VERIFIED.

## Checkpoint trước — 2026-12-11, v0.6.7 Excel Nhân viên mới 11 cột + snapshot xuất `DEPLOYMENT SUCCESS`

- Người dùng duyệt 11 cột. LAN chạy image `1aec812706fa` (v0.6.7), migration 11, trigger
  `ocr_export_snapshot_immutable`. Nội dung: `docs/CHANGELOG.md` v0.6.7.
- Kiểm chứng: `verify_system.py` 480/0; frontend 81/81 Edge + Chrome; e2e PG17 cô lập
  `.cache/v067-excel/e2e_qa.py` 79/79 (Excel 8/9/11/9, ngày/SĐT/ô trống, lần xuất cũ chỉ ra bản
  tái tạo có nhãn, xuất mới lưu snapshot, tải lại byte-identical sau khi sửa hồ sơ, DB chặn
  ghi đè snapshot, 49 dấu cũ giữ nguyên); export QA `.cache/v067-excel/export_qa.py` PASS;
  browser acceptance PASS, 0 lỗi console; candidate proof `.cache/v067-candidate-proof.json`.
- Backup `.cache/deployment-backup-20261211T110604Z-f860f441`; READY
  `.cache/deployment-readiness-20261211-181220-b3bc3a15.json`; rollout
  `.cache/rollout-20261211-181325-0b8468af`; rollback image
  `ocr-quyet-dinh:before-revocation-20261211-181325-0b8468af` (về v0.6.6; v0.6.6 bỏ qua cột
  snapshot — trong thời gian rollback, "Tải lại" sẽ tái tạo thay vì trả bản gốc).
- Fingerprint trước = sau (documents `dfd3734f…`, 71/49/1, audit 0/18/31). Live: 1 lần xuất cũ
  `NOT_STORED`, 0 snapshot, 0 hồ sơ có tiểu sử; Excel live 8/9/11/9.
- Giới hạn: lần xuất cũ (13:30 ngày 11/12, v0.6.2, layout 8/7/5/9) không có tệp gốc; bản tải lại
  là bản tái tạo theo dữ liệu/định dạng hiện tại (49/49 hồ sơ còn, 0 sửa sau xuất theo updated_at).
- Quyết định 2026-12-12: người dùng chọn "Giữ như hiện tại" cho lần xuất cũ — chỉ bản tái tạo
  có nhãn theo định dạng hiện tại; không thêm bản tái tạo bố cục 8/7/5/9, không nhập tệp gốc.
- Còn chờ: OCR lại có kiểm soát hồ sơ cũ (Điều chuyển: "Để sau"; Nhân viên mới: tiểu sử trống).

## Checkpoint trước — 2026-12-11, v0.6.6 Tiểu sử Nhân viên mới `DEPLOYMENT SUCCESS`

- LAN chạy image `8c3854a7b61d` (v0.6.6), migration 10, PostgreSQL 17. Nội dung:
  `docs/CHANGELOG.md` v0.6.6.
- Kiểm chứng: `verify_system.py` 478/0; frontend 81/81 Edge + Chrome; e2e PG17 cô lập
  `.cache/v066-employee/e2e_qa.py` 64/64 (2 poster tham chiếu: mọi trường đúng hoặc
  REVIEW, "từ ngày" không thành ngày gia nhập, 71 hồ sơ cũ không đổi, 49 dấu xuất giữ,
  Excel 8/9/5/9); export QA PASS; browser acceptance PASS, 0 lỗi console; candidate proof
  `.cache/v066-candidate-proof.json`.
- Benchmark (riêng tư, `.cache/v066-employee/score.py`): dev = 2 poster người dùng gán
  nhãn; holdout = 4 poster do Claude gán nhãn trước khi chạy (chưa được người dùng xác
  nhận). 0 trường sai mà không REVIEW. 29 poster: median 2,15 → 3,59 s, p95 2,77 → 4,71 s,
  RSS ~60 MiB. 71 ảnh production: 0 đổi phân loại, 0 đổi loại khác, 0 đổi 3 trường lõi;
  2 hồ sơ SUCCESS → REVIEW do trường tiểu sử khác nhau giữa hai lượt đọc.
- Backup `.cache/deployment-backup-20261211T104024Z-e725f4a8` (71); READY
  `.cache/deployment-readiness-20261211-174911-bfd7c869.json`; rollout
  `.cache/rollout-20261211-175012-77fa148c`; rollback image
  `ocr-quyet-dinh:before-revocation-20261211-175012-77fa148c` (về v0.6.5; v0.6.5 bỏ qua
  cột mới nullable).
- Fingerprint trước = sau (documents md5 `dfd3734f…`, 71/49/1, audit 0/18/31); 0/71 hồ sơ
  có giá trị ở cột tiểu sử mới (không backfill).
- Lưu ý môi trường: `run_grade_browser.py` cần `NODE_PATH` trỏ tới node_modules có
  playwright, nếu không sẽ lỗi "Cannot find module 'playwright'".
- Chờ quyết định: (1) thêm cột tiểu sử vào sheet Nhân viên mới (đề xuất trong báo cáo);
  (2) OCR lại có kiểm soát hồ sơ Điều chuyển cũ (người dùng đã chọn "Để sau").
- Hạn chế còn lại: chữ thư pháp (layout B) chưa đọc được; tên hoa có dấu (vd "NGUYỄN")
  hay đọc sai → luôn REVIEW.

## Checkpoint trước — 2026-12-11, v0.6.5 Excel Điều chuyển 9 cột `DEPLOYMENT SUCCESS`

- Người dùng duyệt "Duyệt 9 cột". LAN chạy image `ce83506d06fd` (v0.6.5), PostgreSQL 17
  Healthy, migration 9. Nội dung: `docs/CHANGELOG.md` v0.6.5.
- Kiểm chứng: `verify_system.py` 464/0; frontend 80/80 Edge + Chrome; e2e PG17 cô lập
  `.cache/v064-transfer/e2e_qa.py` 39/39 (Excel 8/9/5/9, dòng ảnh mẫu đủ chức vụ hiện
  tại/email); export-new 35/35; browser acceptance Edge/Chrome PASS, 0 lỗi console;
  candidate proof `.cache/v065-candidate-proof.json`.
- Backup `.cache/deployment-backup-20261211T094452Z-86dfa5b3` (71); READY
  `.cache/deployment-readiness-20261211-164709-aad7f5e5.json`; rollout
  `.cache/rollout-20261211-164822-21eb29bf`; rollback image
  `ocr-quyet-dinh:before-revocation-20261211-164822-21eb29bf` (về v0.6.4).
- Fingerprint trước = sau (md5 `dfd3734f…`): 71 hồ sơ, 49 dấu xuất, 1 lần xuất, audit
  0/18/31, ảnh 71/71, log 0 ERROR. Excel live: 8/9/5/9, header đúng, 31 dòng Điều chuyển,
  phone text, ngày native; cột Chức vụ hiện tại/Email trống ở 31/31 (hồ sơ OCR cũ).
- Bước kế tiếp có thể: OCR lại có kiểm soát các hồ sơ Điều chuyển cũ để điền 2 cột mới
  (cần người dùng duyệt; raw_text lưu đã che email nên không lấy lại được từ DB).

## Checkpoint trước — 2026-12-11, v0.6.4 Trích xuất Điều chuyển `DEPLOYMENT SUCCESS`

- LAN chạy image `290da2e4f0be` (v0.6.4), PostgreSQL 17 Healthy, migration vẫn 9.
- Nội dung: `docs/CHANGELOG.md` v0.6.4. Bằng chứng riêng tư: `.cache/v064-transfer/`
  (baseline/benchmark/e2e, `ground_truth.private.json` chỉ cho ảnh mẫu người dùng gửi).
- Baseline (image v0.6.3) ảnh mẫu: đúng loại, 4/6 trường, thiếu chức vụ mới + công
  trình đích, không có chức vụ hiện tại/email. Sau: 8/8 khớp ground truth, SUCCESS.
- Benchmark 71 ảnh production (offline, `--network none`, đọc bản sao): 0 thay đổi
  phân loại; 0 thay đổi ở 39 hồ sơ loại khác; 31/32 Điều chuyển giữ nguyên 6 trường,
  1 hồ sơ (ảnh mẫu) từ thiếu → đủ; email = giá trị dòng OCR 32/32; ~2.5 s/ảnh, RSS ~98 MiB.
- Kiểm chứng: `verify_system.py` 464/0; frontend 80/80 Edge và Chrome; e2e PG17 cô lập
  `.cache/v064-transfer/e2e_qa.py` 38/38 (gồm tự lưu, batch 20, 409, tải lại, ảnh mẫu
  8 trường, thiếu email vẫn lưu, sửa/duyệt tách, Excel 7 cột); export-new 35/35;
  browser acceptance Edge/Chrome PASS; candidate proof `.cache/v064-candidate-proof.json`.
- Backup `.cache/deployment-backup-20261211T090512Z-f7cbe43b` (71 hồ sơ); READY
  `.cache/deployment-readiness-20261211-161442-18261d66.json`; rollout
  `.cache/rollout-20261211-161559-b7f0ea29`; rollback image
  `ocr-quyet-dinh:before-revocation-20261211-161559-b7f0ea29` (về v0.6.3).
- Fingerprint trước = sau (md5 `dfd3734f…`, gồm chuc_vu_cu/email): 71 hồ sơ, 49 dấu
  xuất, 1 lần xuất, audit 0/18/31, ảnh 71/71, log 0 ERROR.
- Còn lại: Excel Điều chuyển 9 cột chỉ là đề xuất; hồ sơ PNG ảnh mẫu đã tải lên trước
  v0.6.4 vẫn giữ kết quả OCR cũ (thiếu 2 trường) vì không tự OCR lại; ground truth độc
  lập mới có 1 ảnh.

## Checkpoint trước — 2026-12-11, v0.6.3 Tự lưu OCR `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `f02f2bc54a9b`, image `cb160ba56b11`
  (v0.6.3). PostgreSQL 17 `2ebebb0be61b` Healthy. Không migration (vẫn 9).
- Nội dung: `docs/CHANGELOG.md` v0.6.3. Phiên bị ngắt do usage limit rồi tiếp tục:
  READY cũ bị stale (sửa test sau READY) → tạo lại; thêm giữ bản nháp khi 409 →
  READY cuối `.cache/deployment-readiness-20261211-142853-357492b1.json`
  (source `fbc490225f02…`). Backup `.cache/deployment-backup-20261211T065651Z-25108dd3`;
  rollback v0.6.2 runtime + PG17 restore + boot rollback PASS (70, 455 test).
- Kiểm chứng trên source cuối: `verify_system.py` 455 PASS/0 skip; frontend 80/80 Edge 158
  và Chrome 158; candidate proof `.cache/v063-candidate-proof.json` PASS; trên đúng
  image `cb160ba56b11`: harness tự lưu `.cache/v063-autosave-qa/` 22/22 (10 ảnh không
  bấm Lưu: 3 SUCCESS/7 REVIEW/0 VERIFIED/0 dấu xuất, refresh/mở lại giữ trường, sửa 1 →
  chỉ 1 đổi, 409 khi sửa bằng bản cũ, tải lại không ghi đè, batch 20, 70 hồ sơ + 49 dấu
  xuất giữ nguyên); harness xuất mới `.cache/v062-export-qa/` 35/35; browser
  acceptance Edge/Chrome PASS, 0 lỗi console.
- Rollout `.cache/rollout-20261211-143701-424ac868`; rollback image
  `ocr-quyet-dinh:before-revocation-20261211-143701-424ac868` (về v0.6.2).
- Fingerprint trước = sau: md5 `c00d487f74cc8149aed55ea65c932255` (70 hồ sơ, gồm dấu
  xuất), 49 hồ sơ đã xuất, 1 lần xuất (md5 `58cff414…`), lifecycle 0, grade 18,
  deletions 31; ảnh 70/70; `check_deployment.py --read-only` PASS (migration 9, 4 sheet);
  log 0 ERROR. UI live (Edge pane, chỉ đọc): "Đã lưu tự động", "Cần duyệt", Lưu thay đổi
  khóa khi chưa sửa, "Xác nhận đã duyệt", không có Thử lại OCR (0 hồ sơ OCR lỗi).
- Giới hạn: đường OCR lỗi chỉ kiểm bằng engine giả lập trong integration test; Chrome
  chỉ nghiệm thu trên stack riêng, không mở UI production.

## Checkpoint trước — 2026-12-11, v0.6.2 Xuất hồ sơ mới `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `1855cd4bd6ee`, image `e8a2ac041db8`
  (v0.6.2). PostgreSQL 17 `2ebebb0be61b` Healthy; migration 9 áp dụng khi khởi động.
- QA bổ sung theo yêu cầu người dùng trên bản sao production (snapshot
  `.cache/deployment-backup-20261211T062022Z-0cc949af`, 70 hồ sơ, PG17 riêng, đúng
  image v0.6.2): `.cache/v062-export-qa/export_qa.py` →
  `0f96f3fdfcf24d96b2fba29008870013/report.json` **35/35 PASS** (lần đầu 49 hồ sơ:
  Điều chuyển 31, NV mới 18; file = đánh dấu = quy tắc xuất; 21 hồ sơ REVIEW/UNKNOWN
  không bị đánh dấu; bấm lại 409 không batch trùng; "Xuất toàn bộ" độc lập; tải lại
  đúng nội dung; mất kết nối → batch tạo 1 lần, tải lại từ lịch sử, thử lại 409;
  hai người cùng bấm [200, 409]; hồ sơ VERIFIED mới → lần sau chỉ chứa hồ sơ đó;
  70 hồ sơ giữ nguyên ngoài dấu xuất, updated_at/ảnh/audit không đổi; dọn sạch).
  Mã thoát 1 của harness do lệnh print cuối không in được Unicode ra console, sau
  khi báo cáo đã ghi.
- Guard trước rollout: production không đổi so với snapshot 11:50 (md5
  `ac50fdc13f7a20cf6066a1febc231536`, 70); `check_readiness.py --report` READY không
  stale; `check_candidate_proof.py` PASS. Không cần backup/restore lại.
- Rollout `.cache/rollout-20261211-132230-f255bb53`; rollback image
  `ocr-quyet-dinh:before-revocation-20261211-132230-f255bb53` (về v0.6.1).
- Hậu kiểm chỉ đọc: health 0.6.2; migration 9; 70 hồ sơ + audit trùng snapshot;
  0 hồ sơ có dấu xuất, 0 batch (không backfill); ảnh 70/70; `check_deployment.py
  --read-only` PASS (migration 9, 4 sheet); log 0 ERROR; 0 POST /api/exports.
  UI live: "↓ Xuất hồ sơ mới (49)" và "↓ Xuất toàn bộ" hiển thị; Lịch sử xuất ẩn
  vì chưa có lần xuất. Không thử xuất thật trên production.

## Checkpoint trước — 2026-12-11, v0.6.2 Xuất hồ sơ mới `ACCEPTED, NOT DEPLOYED`

- Tính năng: `docs/CHANGELOG.md` v0.6.2. Production vẫn v0.6.1.
- Production 2026-12-11 10:33–10:40: người dùng tải lại 5 ảnh Kiêm nhiệm → 5 hồ sơ
  UNKNOWN cũ được phân loại lại thành Kiêm nhiệm (cùng ID, trigger
  `duplicate_upload_reclassification`); thêm 2 hồ sơ Kiêm nhiệm mới. Tổng 70 hồ sơ;
  UNKNOWN còn 5.
- Kiểm chứng: `verify_system.py` 453 PASS/0 skip; frontend 79 PASS Edge/Chrome 158.
  Backup `.cache/deployment-backup-20261211T044748Z-ac2b32e2`; rollback report
  `.cache/v062-rollback.json` (nguồn v0.6.1 `1da365089d63`), runtime PASS; PG17
  restore + migration 9 không backfill + boot rollback v0.6.1 PASS (70, 453 test).
  READY `.cache/deployment-readiness-20261211-115007-99ffe4b9.json` (có hạn dùng;
  kiểm lại trước khi rollout). Candidate image `e8a2ac041db8`, proof
  `.cache/v062-candidate-proof.json` PASS; browser Edge/Chrome PASS; harness Kiêm
  nhiệm trên snapshot sáng 79/79 PASS.
- Rollout bị bộ phân loại an toàn chặn vì người dùng chưa yêu cầu triển khai;
  chờ người dùng xác nhận. Snapshot trước rollout:
  `.cache/v062-predeploy-snapshot.private.txt` (md5 `ac50fdc13f7a20cf6066a1febc231536`, 70).

## Checkpoint trước — 2026-12-11, v0.6.1 `DEPLOYMENT SUCCESS` (Kiêm nhiệm: tải lại ảnh cũ, Email)

- LAN `http://192.168.2.188:8001` chạy app `4c01f68bc80e`, image `1da365089d63`
  (v0.6.1). PostgreSQL 17 `2ebebb0be61b` Healthy; migration 8 áp dụng khi khởi động.
- Root cause và thay đổi: `docs/CHANGELOG.md` v0.6.1. Thiết kế/số đo:
  `docs/KIEM_NHIEM_DESIGN.md` mục 6. Nhãn email bổ sung vào
  `.cache/v060-kiemnhiem/labels.private.json` (ảnh 2–5 do Claude đọc, cần người
  dùng xem lại).
- Kiểm chứng: `verify_system.py` 452 PASS/0 skip; frontend 77 PASS Edge 158/Chrome
  158; QA cô lập (PG17 restore + đúng image v0.6.1)
  `.cache/v061-kiemnhiem-qa/kiemnhiem_qa.py` → `f5979f94e2cb46a3b829014ede6e56ca/report.json`
  79/79 PASS (tải lại ảnh cũ → phân loại lại cùng ID; luồng A ảnh mới; luồng B
  xác nhận loại; lỗi API/retry/xác nhận song song; Excel 4 sheet 8/7/5/9; 63 hồ sơ
  khác và 5 UNKNOWN không liên quan giữ nguyên; dọn sạch). Lưu ý: một lần chạy
  trước của harness để sót container do biến trong harness đè danh sách dọn dẹp —
  đã xóa tay và sửa harness. Browser acceptance Edge/Chrome trên đúng image PASS.
- Backup `.cache/deployment-backup-20261211T031453Z-23caf8cf`; rollback report
  `.cache/v061-rollback.json` (nguồn v0.6.0 `42158d229808`), runtime PASS; PG17
  restore + migration 8 không backfill + boot rollback v0.6.0 PASS (68, 452 test).
  READY `.cache/deployment-readiness-20261211-101646-ea473e45.json`; candidate proof
  `.cache/v061-candidate-proof.json` PASS.
- Rollout `.cache/rollout-20261211-102304-c8fcc224`; rollback image
  `ocr-quyet-dinh:before-revocation-20261211-102304-c8fcc224` (về v0.6.0; app cũ
  bỏ qua cột email).
- Hậu kiểm chỉ đọc: health 0.6.1, `check_deployment.py --read-only` PASS
  (migration 8, 4 sheet, cột [8,7,5,9]); md5 `documents` trước/sau trùng
  (`f07593d97364a3a506295bd98732cdb6`, 68); audit 0/18/31 như trước; email 0 giá
  trị; ảnh 68/68; log 0 ERROR; 0 network sót.
- Production KHÔNG bị sửa: 10 UNKNOWN (classifier `anchors-v3`) giữ nguyên tới khi
  người dùng tải lại ảnh gốc hoặc xác nhận loại.

## Ghi chú 2026-12-11 — QA khôi phục 5 hồ sơ Kiêm nhiệm UNKNOWN (không đổi code)

- Sáng 2026-12-11 Docker Desktop không chạy (production không phản hồi); người dùng
  tự bật lại. Sau đó production v0.6.0 trùng tuyệt đối trạng thái sau triển khai
  (md5 `documents` `f07593d97364a3a506295bd98732cdb6`, 68; migration 7).
- Snapshot chỉ đọc `.cache/deployment-backup-20261211T023023Z-e9ab17ba`. Harness
  private `.cache/v060-legacy-qa/legacy_qa.py`: PG17 riêng restore từ snapshot
  (khớp fingerprint + ảnh), bản sao storage, đúng image production v0.6.0 trên mạng
  riêng, cổng 127.0.0.1. Báo cáo `.cache/v060-legacy-qa/f6e8e0bc8e134002a3f7fbdc925ef44d/report.json`:
  **73/73 PASS**.
  - Lỗi API bị từ chối và không đổi dữ liệu: thiếu header xác nhận/cross-site 403,
    type sai/trường thừa/ID sai 422, UUID không có 404, PATCH khi còn UNKNOWN 409.
  - Xác nhận song song 2 lần: [200, 409], vẫn 1 hồ sơ. Xác nhận lại tuần tự: 200,
    cùng ID, cùng kết quả OCR. Tải lại ảnh: duplicate, cùng ID, không thêm dòng.
  - Sau xác nhận: cùng ID, SHA-256, image_path, created_at; type Kiêm nhiệm,
    CONFIRMED (manual), REVIEW. OCR: họ tên, 2 chức vụ, ngày hiệu lực 5/5; SĐT
    4/5 (1 trống); công trình hiện tại 3 chỉ khác dấu gạch + 2 mất dấu; công trình
    kiêm nhiệm 2 chỉ khác dấu gạch + 3 mất dấu.
  - Lỗi khi lưu (ngày sai, trường loại khác, cấp bậc, email, quá dài) 422, không
    đổi dữ liệu. Lưu 7 trường → VERIFIED; lưu lại (retry) vẫn VERIFIED; mở lại
    khớp nhãn; `ocr_json.fields` giữ bằng chứng OCR gốc; VERIFIED không xác nhận
    lại loại được (409).
  - Excel 4 sheet 8/7/5/8; sheet Kiêm nhiệm đúng 5 dòng theo nhãn; 3 sheet cũ
    giống hệt trước. 63 hồ sơ khác (gồm 5 UNKNOWN không liên quan) giống hệt;
    bảng audit/xóa không đổi; ảnh khớp SHA-256.
  - Dọn: 0 container/volume/network sót; bản sao ảnh private đã xóa. Production
    md5 không đổi sau QA.
- Production chưa được sửa: người dùng tự duyệt 5 hồ sơ theo quy trình đã báo.

## Checkpoint trước — 2026-12-10, v0.6.0 `DEPLOYMENT SUCCESS` (Kiêm nhiệm)

- LAN `http://192.168.2.188:8001` chạy app `aab24c2ad6f3`, image `42158d229808`
  (v0.6.0). PostgreSQL 17 `2ebebb0be61b` Healthy, giữ ID/volume; migration 7 đã
  áp dụng khi app khởi động.
- Nhãn 5 ảnh Kiêm nhiệm: `.cache/v060-kiemnhiem/labels.private.json` (người dùng
  xác nhận trong chat 2026-12-10). Probe/kết quả: `.cache/v060-kiemnhiem/`.
- Kiểm chứng: `verify_system.py` 443 PASS/0 skip. Frontend 76 PASS Edge 158 và
  Chrome 158. Stack riêng PG17 + API thật: `.cache/v060-browser-msedge.json`,
  `.cache/v060-browser-chrome.json` (image build trước, cùng mã app) và
  `.cache/v060-browser-final-msedge.json` (đúng image triển khai) PASS — batch
  6 tệp (4 loại + 1 hỏng), duyệt/sửa/lưu Kiêm nhiệm, Excel 4 sheet, Ctrl+V,
  duplicate, restart, xóa đơn/lô.
- Backup `.cache/deployment-backup-20261210T085827Z-79b4f1aa`; rollback report
  `.cache/v060-rollback.json` (tag
  `ocr-quyet-dinh:before-revocation-readiness-20261210-155834-f557890b`, nguồn
  v0.5.9 `638ea56325ba`), runtime PASS; PG17 restore + migration 7 (không
  backfill) + boot rollback v0.5.9 trên DB đã migrate PASS (68 hồ sơ, 443 test).
  READY `.cache/deployment-readiness-20261210-160035-60ef1624.json`. Candidate
  proof `.cache/v060-candidate-proof.json` PASS.
- Rollout `.cache/rollout-20261210-160424-0105cf35`; rollback image
  `ocr-quyet-dinh:before-revocation-20261210-160424-0105cf35` (về v0.5.9; app cũ
  bỏ qua 2 cột mới, hồ sơ Kiêm nhiệm sẽ hiển thị như chưa xác định).
- Hậu kiểm chỉ đọc: health 0.6.0, `check_deployment.py --read-only` PASS
  (migration_version 7, excel_sheets 4), log 0 ERROR, 0 network sót. md5 bảng
  `documents` trước/sau trùng (`f07593d97364a3a506295bd98732cdb6`, 68); theo
  loại: Bổ nhiệm 6, NV mới 21, Điều chuyển 31, UNKNOWN 10; audit lifecycle 0,
  grade 18, deletions 31 như trước; 2 cột mới 0 giá trị; ảnh gốc 68/68.
  Excel: Bổ nhiệm 0, Điều chuyển 31, NV mới 18, Kiêm nhiệm 0 dòng dữ liệu.
- 10 hồ sơ UNKNOWN: 5 trùng SHA-256 với 5 ảnh Kiêm nhiệm mẫu (tải lên dưới
  v0.5.9), 5 không trùng ảnh mẫu. Không tự phân loại lại. Người dùng dùng
  "Xác nhận loại tài liệu → Quyết định kiêm nhiệm" (OCR lại ảnh gốc). Đường
  manual type đã kiểm ở mức xử lý (7/7 trường), chưa chạy qua API thật.
- Chưa làm: kiểm tra nhất quán tên công trình (lặp ở Điều 2) — đề xuất sau.

## Checkpoint trước — 2026-12-10, v0.5.9 `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `290fe2e406ad`, image `638ea56325ba`
  (v0.5.9). PostgreSQL 17 `2ebebb0be61b` Healthy, giữ ID/volume, không migration.
- Nội dung: kiểm tra nhất quán họ tên Điều 1 Bổ nhiệm (`app/appointment_name_check.py`,
  gọi trong `app/document_processing.py`). Số đo trước–sau ở
  `docs/OPTIMIZATION_PLAN.md` mục "Ngoại lệ có đo đạc". Artifact private:
  `.cache/v059-names/` (ảnh bản sao từ backup, nhãn, probe, kết quả).
- Kiểm chứng: `verify_system.py` 433 PASS/0 skip. Backup
  `.cache/deployment-backup-20261210T043258Z-661159d4`; rollback report
  `.cache/v059-rollback.json` (tag
  `ocr-quyet-dinh:before-revocation-readiness-20261210-113303-f17356d4`, nguồn
  v0.5.8 `1961da716a02`), runtime PASS; PG17 restore/migration/rollback boot PASS
  (46 hồ sơ, 433 test). READY `.cache/deployment-readiness-20261210-113458-a5850fce.json`.
  Candidate proof `.cache/v059-candidate-proof.json` PASS. Trình duyệt thật
  Edge `.cache/v059-browser-msedge.json` PASS (không đổi frontend).
- Rollout `.cache/rollout-20261210-113814-bb25549a`; rollback image
  `ocr-quyet-dinh:before-revocation-20261210-113814-bb25549a` (về v0.5.8).
- Hậu kiểm chỉ đọc: health 0.5.9, `check_deployment.py --read-only` PASS, log
  0 ERROR, 0 network sót; md5 bảng `documents` = v0.5.8
  (`64b764f9e6c1288cbe735e59d508025d`, 46); ảnh gốc 46/46; audit 0 lifecycle,
  15 grade như cũ; Excel 1/19/16 dòng, 8/7/5 cột; 33 xuất + 13 chờ.
- Dữ liệu cũ không bị ghi đè: hồ sơ `dffa776c` vẫn lưu tên sai dấu, REVIEW.
  Người dùng cần sửa họ tên trong form rồi Lưu (giá trị đúng đã xác nhận).
  Hồ sơ `c24b5a14` (không nhãn): Điều 1 confidence 63, hòa 2–2 cách viết →
  nên đối chiếu ảnh khi duyệt.

## Checkpoint trước — 2026-12-10, v0.5.8 `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `7adb9a6499d1`, image `1961da716a02`
  (v0.5.8). PostgreSQL 17 `2ebebb0be61b` Healthy, giữ ID/volume, không migration.
- Chuỗi kiểm chứng trên source cuối: `verify_system.py` 422 PASS/0 skip. Backup
  `.cache/deployment-backup-20261210T021318Z-ee15e5a8`. Rollback report
  `.cache/v058-rollback.json` (tag
  `ocr-quyet-dinh:before-revocation-readiness-20261210-091324-a0677fe1`, nguồn
  v0.5.7 `0d3512d7a716`), runtime PASS. PG17 restore, migration, boot rollback
  PASS (46 hồ sơ, 422 test, network tự dọn). READY
  `.cache/deployment-readiness-20261210-091525-34ed1890.json`. Candidate proof
  `.cache/v058-candidate-proof.json` PASS. Trình duyệt thật trên đúng image
  (Edge 158) `.cache/v058-browser-final-msedge.json` PASS; Chrome 158 PASS trên
  bản build trước cùng mã app (`.cache/v058-browser-chrome.json`).
- Rollout `.cache/rollout-20261210-091843-a5d47341`; rollback image
  `ocr-quyet-dinh:before-revocation-20261210-091843-a5d47341` (về v0.5.7).
- Hậu kiểm chỉ đọc qua IP LAN: health 0.5.8, `check_deployment.py --phase after
  --read-only` PASS, log 0 ERROR, 0 network sót. 46 active = 33 xuất + 13 chờ,
  `pending_counts` khớp summary; Bổ nhiệm 6 chờ lý do `OCR_REVIEW` (trạng thái
  REVIEW đã lưu). Excel 1/19/16 dòng, 8/7/5 cột. 6 hồ sơ Bổ nhiệm: 0 cảnh báo
  hiển thị, `ngay_ky` trống, Ngày hiệu lực có, khung `located`. md5 toàn bảng
  `documents` (ngày, trạng thái, `ocr_json`, cảnh báo, `updated_at`) trước/sau
  trùng → không ghi DB. Browser live: `#ngayKy` ẩn, 6 ô hiển thị, không tô đỏ
  trường thiếu, khung hiện "Chưa đọc được ngày ký — …", 0 lỗi console; không lưu.
- Việc của người dùng: mở từng hồ sơ Bổ nhiệm chờ duyệt và bấm Lưu → VERIFIED →
  xuất Excel với NGÀY KÝ = Ngày hiệu lực. Chưa kiểm chứng trên dữ liệu thật vì
  thao tác này ghi DB.

## Checkpoint trước — 2026-12-10, v0.5.8 Ngày ký tùy chọn `ACCEPTED, NOT DEPLOYED`

- Yêu cầu người dùng: bỏ ô Ngày ký (thường trùng Ngày hiệu lực); đọc được ngày
  ký thì giữ, không thì dùng Ngày hiệu lực. Người dùng chọn: giữ cột NGÀY KÝ
  trong Excel, thiếu thì lấy Ngày hiệu lực; giữ khung ảnh để tham khảo.
- Mã: `app/appointment_extractor.py` (`REQUIRED` bỏ `ngay_ky`,
  `LEGACY_SIGNING_WARNING`), `app/excel.py` (fallback lúc xuất), `app/main.py`
  (ẩn cảnh báo cũ, version 0.5.8), `static/*` (ẩn `#ngayKy`, không gửi
  `ngay_ky`, TSV fallback, `#signingValue`), `scripts/check_deployment.py`
  (điều kiện theo version). Không đổi schema, OCR, Excel 8/7/5.
- Kiểm chứng: `verify_system.py` 422 PASS/0 skip. Frontend 73 PASS Edge 158 và
  Chrome 158. Image `ocr-quyet-dinh:candidate-v058` (`751c4b7f258a`):
  `.cache/v058-candidate-proof.json` PASS (2 ảnh có nhãn: ngày ký không đọc
  được, lưu VERIFIED không nhập ngày ký, Excel F = G = Ngày hiệu lực);
  `.cache/v058-browser-msedge.json`, `.cache/v058-browser-chrome.json` PASS
  (khung định vị, `#ngayKy` ẩn, PATCH không có `ngay_ky`, hồ sơ cũ/mới, Excel).
- Script nghiệm thu sửa sau khi build image (chỉ scripts, không vào image):
  READY mới sẽ tính lại digest khi triển khai.
- Production vẫn v0.5.7 (`725118e3ed45`). Sau khi triển khai, 6 hồ sơ Bổ nhiệm
  cũ vẫn REVIEW tới khi người duyệt bấm Lưu (không tự nâng trạng thái).
- Kế tiếp (cần phê duyệt): backup → restore/rollback → READY → candidate proof
  → deploy app-only → postcheck chỉ đọc.

## Checkpoint trước — 2026-12-10, v0.5.7 `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `725118e3ed45`, image `0d3512d7a716`
  (v0.5.7). PostgreSQL 17 `2ebebb0be61b` Healthy, giữ ID/volume, không migration.
- Chuỗi kiểm chứng: `verify_system.py` 421 PASS/0 skip trên source cuối. Backup
  `.cache/deployment-backup-20261210T012051Z-4e616438`. Rollback report
  `.cache/v057-rollback.json` (tag `ocr-quyet-dinh:before-revocation-readiness-20261210-082101-f5df8b33`),
  runtime `.cache/v057-rollback-runtime.json` PASS. PG17 restore, migration,
  boot rollback PASS (46 hồ sơ, 421 test, network tự dọn). READY
  `.cache/deployment-readiness-20261210-082303-17468c0c.json`. Candidate proof
  `.cache/v057-candidate-proof.json` PASS (gồm 2 ảnh Bổ nhiệm có nhãn). Nghiệm
  thu trình duyệt thật trên đúng image v0.5.7 (Edge 158)
  `.cache/v057-browser-msedge.json` PASS; Chrome 158 PASS trên image
  `candidate-signing` cùng mã app (chỉ khác chuỗi version).
- Rollout `.cache/rollout-20261210-082614-f88ca5b9`; rollback image
  `ocr-quyet-dinh:before-revocation-20261210-082614-f88ca5b9` (về v0.5.6).
- Hậu kiểm chỉ đọc qua IP LAN: health 0.5.7, `check_deployment.py --phase after
  --read-only` PASS, log 0 ERROR, 0 network sót. 46 active = 33 xuất + 13 chờ,
  `pending_counts` khớp summary. Excel 1/19/16 dòng, 8/7/5 cột, mở sheet Điều
  chuyển. 6 hồ sơ Bổ nhiệm thật: endpoint trả `located` (lần hai dùng cache), bbox
  đều ở dòng đầu trang phải; md5 snapshot (ngày, trạng thái, `ocr_json`,
  `updated_at`) trước/sau trùng, 0 hồ sơ có `signing_region` → không ghi DB.
  Browser live: khung hiện, `located`, Ngày ký trống, 0 lỗi console; không lưu.
- Chưa kiểm chứng: người dùng nhập/lưu Ngày ký thật trên 6 hồ sơ (để người duyệt
  tự làm), máy/VLAN khác.

## Checkpoint trước — 2026-12-10, khung đối chiếu Ngày ký `ACCEPTED, NOT DEPLOYED`

- Giai đoạn 4 giữ `NO ALGORITHM CHANGE — INSUFFICIENT MEASURED IMPROVEMENT`.
  OCR tiếp chỉ sau khi có 20–30 ảnh gán nhãn độc lập (ba loại).
- Mã: `app/appointment_extractor.py` (`signing_region`, `SIGNING_LINE`),
  `app/document_processing.py` (`ocr_json.signing_region` cho Bổ nhiệm),
  `app/main.py` (`GET /api/documents/{id}/signing-region`, cache RAM),
  `static/index.html|app.js|style.css` (`#signingPanel`). Không đổi schema,
  Excel 8/7/5, nghiệp vụ hai loại còn lại. Version vẫn 0.5.6 → cần bump 0.5.7
  (main.py, run_grade_browser.py 2 chỗ, verify_candidate_runtime.py, README)
  trước READY nếu triển khai.
- Kiểm chứng: unit+integration `verify_system.py` 421 PASS/0 skip. Frontend
  73 PASS Edge 158 và Chrome 158. Stack riêng (image
  `ocr-quyet-dinh:candidate-signing` `db606d537587`, PG17 riêng, API thật):
  `.cache/signing-accept-msedge.json`, `.cache/signing-accept-chrome.json`
  PASS — 2 ảnh có nhãn định vị đúng (bbox [537,136,1049,236] và
  [911,244,1686,367]), đủ lề, chữ số không bị cắt (ảnh chụp private
  `signing-*.private.png` trong thư mục grade-browser tương ứng); Ngày ký trống
  ban đầu, nhập tay, PATCH và GET lại khớp nhãn, Ngày hiệu lực giữ nguyên;
  hồ sơ mới `stored`, hồ sơ cũ (xóa toạ độ trong DB thử) `located` cùng bbox,
  lần hai dùng cache, DB không bị ghi, trường không đổi. Excel 8/7/5.
- Timeout cũ dòng 298 (`verify_grade_browser.cjs`): lỗi điều kiện chờ của script,
  không phải regression. Baseline v0.5.6 FAIL 1 lần/PASS 1 lần cùng kịch bản.
  Ảnh tổng hợp chứa "Chỉ huy trưởng" nên OCR đã đề xuất 2D; script gõ lại cùng
  chức vụ → gợi ý mới chờ 250 ms + request, `capBac` vẫn 2D nên chờ cũ qua ngay;
  click Xác nhận lúc pending bị UI từ chối đúng thiết kế → lưu nháp → không bao
  giờ "Đã xác nhận ·". Tái hiện xác định bằng test frontend (gate request).
  Sửa: chờ trạng thái "Đề xuất tự động…" rồi chờ "Đã xác nhận lựa chọn". Không
  tăng timeout.
- Production không đổi: app `95f472afba7f`/v0.5.6, DB `2ebebb0be61b`; 6 hồ sơ
  Bổ nhiệm vẫn REVIEW, Ngày ký trống. Hai container có StartedAt mới
  2026-12-10 00:56 UTC cùng lúc, restarts=0 — khớp host/Docker Desktop khởi
  động lại; không có lệnh nào của phiên vào compose production (chưa kiểm
  chứng nguyên nhân).
- Kế tiếp (cần phê duyệt): bump 0.5.7 → backup → restore/rollback → READY →
  candidate proof → deploy app-only → postcheck chỉ đọc (khung định vị cho 6
  hồ sơ cũ qua đường `located`, không ghi).

## Ghi chú 2026-12-09 — giai đoạn 4 (chỉ đo, chưa đổi code)

- Kết quả đo chi tiết ở `docs/OPTIMIZATION_PLAN.md` mục "Kết quả đo 2026-12-09".
  Không biến thể OCR nào đạt chuẩn → không sửa `app/`, production vẫn v0.5.6.
- Artifact private (có dữ liệu nhân sự, không commit/không chia sẻ):
  `.cache/phase4-baseline.private.log`, `.cache/ocr-environment-*` mới nhất,
  `.cache/phase4-probe/` (probe scripts, `results.private.json`,
  `digits.private.json`, `gold.private.json` xuất chỉ-đọc từ DB).
- Chờ người dùng chọn hướng tiếp (crop ngày ký trong form, mở rộng gold, hay dừng).

## Checkpoint trước — 2026-12-09, v0.5.6 `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `95f472afba7f`, image
  `71c296421124`. PostgreSQL 17.12 `2ebebb0be61b` Healthy, giữ ID/volume.
  Không có migration. Nội dung giai đoạn 2: `review=true` cùng
  `pending_counts` ở `/api/documents` (`export_ready_condition`, null-safe),
  badge tab, ô "Chỉ hồ sơ cần duyệt", thanh "Cần duyệt k/N", nút "Lưu & mở hồ
  sơ tiếp", phím tắt Ctrl+Enter và Alt+←/→, đánh dấu trường thiếu/chưa chắc.
- File: `app/main.py`, `static/index.html`, `static/app.js`, `static/style.css`,
  `tests/frontend.test.cjs`, `tests/test_system_integration.py`. Version 0.5.6
  trong `app/main.py`, `run_grade_browser.py`, `verify_candidate_runtime.py`, README.
- Kiểm chứng: `verify_system.py` 411 PASS. Frontend 68 PASS Edge/Chrome 158.
  Backup `.cache/deployment-backup-20261209T093507Z-e505a6f4`. Restore PG17,
  migration và boot rollback PASS (46 hồ sơ, 411 test, network tự dọn). READY
  `.cache/deployment-readiness-20261209-163748-2d6c0cee.json`. Candidate proof
  `.cache/v056-candidate-proof.json` PASS.
- Rollout `.cache/rollout-20261209-163847-43de6330`, rollback image
  `ocr-quyet-dinh:before-revocation-20261209-163847-43de6330` (về v0.5.5).
  Hậu kiểm `check_deployment.py --phase after --read-only` qua IP LAN PASS.
  Trên dữ liệu thật: `review=true` trả 13 dòng, `pending_counts` khớp từng loại
  với số bị loại trong summary (NV mới 6, Bổ nhiệm 6, UNKNOWN 1). 46 active =
  33 xuất + 13 chờ. Excel 1/19/16 dòng, mở sheet Điều chuyển. Browser live:
  badge 13/0/6/6, lọc ra 13 dòng, mở hồ sơ đầu hiện "Cần duyệt 1/13", 0 lỗi
  console. Không lưu/ghi production khi nghiệm thu. Log 0 ERROR, 0 network sót.
- Chưa kiểm chứng: thao tác "Lưu & mở tiếp" và phím tắt trên dữ liệu thật
  (người dùng tự duyệt), máy/VLAN khác.
- Kế tiếp: người dùng duyệt 13 hồ sơ chờ bằng luồng mới. Giai đoạn 4 (thuật
  toán) theo `docs/OPTIMIZATION_PLAN.md`.

## Checkpoint trước — 2026-12-09, v0.5.5 `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `9a3cb84e757f`, image
  `fe3ec6b08a59`. PostgreSQL 17.12 `2ebebb0be61b` Healthy, giữ ID/volume.
  Không có migration. Nội dung giai đoạn 3: cache ngôn ngữ Tesseract, hàng chờ
  OCR `QUEUED` (45 s, tối đa 8), danh sách/tóm tắt/Excel dùng bản ghi rút gọn,
  tìm kiếm không dấu qua `translate()`. Xem CHANGELOG.
- File: `app/ocr.py`, `app/main.py`, `app/db.py`, `app/search.py`,
  `static/app.js`, tests mới `tests/test_search_and_ocr_cache.py` và 2 test
  integration. Version 0.5.5 trong `app/main.py`, `run_grade_browser.py`,
  `verify_candidate_runtime.py`, README.
- Kiểm chứng: `verify_system.py` 410 PASS trên source cuối, frontend 67 PASS
  Edge/Chrome. Backup `.cache/deployment-backup-20261209T080143Z-de3f09cd`.
  Restore PG17, migration và boot rollback PASS (43 hồ sơ, 410 test).
  `private_network_removed: true` xác nhận script tự dọn network.
  READY `.cache/deployment-readiness-20261209-150434-6fd380ea.json`. Candidate
  proof `.cache/v055-candidate-proof.json` PASS (poster, Bổ nhiệm thật, Excel).
- Rollout `.cache/rollout-20261209-150530-ef69a3c2`, rollback image
  `ocr-quyet-dinh:before-revocation-20261209-150530-ef69a3c2` (về v0.5.4).
  Hậu kiểm `check_deployment.py --phase after --read-only` qua IP LAN PASS.
  Health 0.5.5. Danh sách 43 dòng 66,8 KB, không còn trường bị lược. 3 tên có
  dấu tìm bằng bản không dấu cho kết quả ≥ bản có dấu. Summary 18/25. Excel
  1/19/1 dòng, 8/7/5 cột, mở sheet Điều chuyển. Log app 0 ERROR, browser 0
  lỗi console, 0 network probe sót.
- Chưa kiểm chứng: thời gian OCR thực trong Docker sau cache, hàng chờ OCR
  dưới tải nhiều người thật, máy/VLAN khác.
- Người dùng xác nhận ngày 2026-12-09: sau khi bấm "Xác nhận cấp bậc", file
  xuất có dữ liệu sheet Nhân viên mới. Chỉ đọc LAN cùng ngày thấy summary
  33 xuất / 13 chờ. Nhân viên mới có 15 dòng xuất, 6 hồ sơ còn chờ cấp bậc
  (thiếu trường hoặc chưa có đề xuất). Bổ nhiệm 0/6 vì OCR_REVIEW, còn 1 hồ
  sơ chưa xác định loại. Workbook 1/19/16 dòng.
- Kế tiếp: duyệt 6 hồ sơ Nhân viên mới và 6 Bổ nhiệm còn chờ. Sau đó làm
  giai đoạn 2 (UI) hoặc 4 (thuật toán) theo `docs/OPTIMIZATION_PLAN.md`.

## Checkpoint trước — 2026-12-09, v0.5.4 `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `39c386c1190f`, image
  `397eddbd1ee9`. PostgreSQL 17.12 `2ebebb0be61b` Healthy, giữ ID/volume
  (container DB khởi động 07:27:45 UTC, trước mọi lệnh Docker của phiên này).
  Không có migration mới. Plan tổng: `docs/OPTIMIZATION_PLAN.md`.
- Thay đổi: workbook mở vào sheet đầu tiên có dữ liệu, `GET /api/export/summary`,
  `POST /api/employee-grade/confirm-batch`, UI tóm tắt xuất, tải bằng fetch,
  hộp thoại xác nhận cấp bậc. Chẩn đoán trước đó: file cũ không rỗng, nhưng
  mở vào sheet Bổ nhiệm trống, còn Nhân viên mới 0/18 có cấp bậc CONFIRMED.
- Kiểm chứng: `verify_system.py` 404 PASS trên source cuối. Frontend 67 PASS
  trên Edge/Chrome 158 (source static không đổi sau lượt này). Backup
  `.cache/deployment-backup-20261209T074400Z-cb0e2161`, restore PG17,
  migration và boot rollback PASS (43 hồ sơ, 404 test). READY
  `.cache/deployment-readiness-20261209-144732-c6d464b8.json`. Candidate proof
  `.cache/v054-candidate-proof.json` PASS, kể cả poster, Bổ nhiệm thật và Excel.
- Rollout `.cache/rollout-20261209-144840-6ad272e7`, rollback image
  `ocr-quyet-dinh:before-revocation-20261209-144840-6ad272e7`. Hậu kiểm
  `check_deployment.py --phase after --read-only` qua IP LAN PASS. Health
  0.5.4, summary 18 xuất / 25 chờ. Workbook 1/19/1 dòng, 8/7/5 cột, mở vào
  "Điều chuyển". Log app 0 ERROR/Traceback. Browser live hiện tóm tắt và nút
  "Xác nhận cấp bậc (18)…", 0 lỗi console. Không ghi production khi nghiệm thu.
- Sự cố đã xử lý: lần restore đầu lỗi "all predefined address pools have been
  fully subnetted". Đã xóa 25 network tạm `ocr_rollback_network_*`,
  `ocr-grade-browser-*`, `ocr_port_probe_*` (0 container), giữ network khác.
- Sau rollout đã sửa công cụ: hai script probe tự xóa network trong `finally`.
  Thêm `scripts/cleanup_private_networks.py` (mặc định dry-run, `--apply`).
  Unit test `tests/test_cleanup_networks.py` PASS. Thử trên Docker thật: đã xóa
  network sót `ocr_rollback_network_e69d…`, bỏ qua network đang dùng,
  helper force-detach rồi xóa network thử. Chưa chạy lại toàn bộ
  `verify_postgres17_backup.py` vì sẽ ghi đè manifest của backup đã dùng.
  Scripts nằm trong `source_digest`, nên READY 2026-12-09 nay đã stale. Lần
  rollout sau cần backup/READY mới.
- Chưa kiểm chứng: thao tác xác nhận cấp bậc hàng loạt trên dữ liệu thật
  (chờ người dùng tự duyệt), Excel desktop mở file, máy/VLAN khác.
- Kế tiếp: người dùng xác nhận cấp bậc và duyệt hồ sơ chờ. Sau đó làm giai
  đoạn 3 theo plan.

## Checkpoint trước — 2026-11-30, v0.5.3 `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `c570bd365b36` với image
  `8f602cfe7e21` và asset `357f8176536b1d13`. PostgreSQL 17.12 container
  `2ebebb0be61b` Healthy, schema 6. Chỉ triển khai service app.
- Trên v0.5.2, Edge và Chrome phát hai sự kiện Ctrl+V thật, mỗi sự kiện có
  một tệp. Cả hai đi vào nhánh xem trước ảnh đơn, nên ảnh thứ hai thay
  ảnh đầu và hàng đợi vẫn rỗng.
- `static/app.js` đọc `ClipboardEvent.clipboardData.files` trước,
  dùng `items` khi cần. Ảnh dán hợp lệ đi vào hàng đợi ngay từ lần đầu,
  giữ ảnh đang chờ, bỏ qua ảnh trùng byte, giữ giới hạn 20 ảnh và bảo toàn
  hành vi dán văn bản. `static/index.html` có hướng dẫn Ctrl+V luôn thấy.
- `scripts/verify_system.py` và bản restore PostgreSQL 17.12 đều có
  401 PASS, 0 FAIL/ERROR/SKIP. Frontend 66 PASS mỗi trình duyệt. Cùng image
  rollout, Edge/Chrome bấm Ctrl+V năm lần rồi OCR một lần, gửi đúng 5 POST
  và lưu đúng 5 hồ sơ trên PostgreSQL test. Lô 15/20, retry, refresh sau
  restart, ba loại OCR, lifecycle và Excel 8/7/5 cũng đạt.
- Nghiệm thu production chỉ đọc từ máy chủ qua IP LAN. Edge/Chrome mỗi
  trình duyệt nhận 5 lần dán bitmap thật từ Windows, giữ đủ 5 ảnh và
  bỏ qua khi dán lại. Explorer cung cấp `files.length=2` trên cả hai.
  Baseline dùng Ctrl+C. Hậu kiểm dùng lệnh Copy của chính Explorer vì
  Windows từ chối chuyển tiêu điểm cho lần thử phím Ctrl+C.
- Backup `.cache/deployment-backup-20261130T081841Z-dd6878a4` đã restore,
  chạy schema 6 và boot rollback v0.5.2. READY mới ở
  `.cache/deployment-readiness-20261130-152650-ffeee330.json`. Hậu kiểm
  khớp 35 hồ sơ, 36 tệp, audit và biên nhận xóa, giữ volume và storage bind.
- Báo cáo `.cache/v053-lan-deployment-result.json` và ảnh 1/3/5 trong
  `.cache/v053-screenshots/{msedge,chrome}/`. Metadata rollback ở
  `.cache/rollout-20261130-152858-f74d48d8/`. Dùng Thêm ảnh/kéo thả nếu
  browser không cung cấp file hoặc không giải mã được TIFF. Chưa kiểm
  thử từ máy/VLAN khác. Khi rollout tiếp, kiểm lại backup và READY.

## Checkpoint trước — 2026-11-30, v0.5.2 `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `a30bf7e64a83`, image
  `b6dd2eb23537` và asset `9db5915d28d92172`. PostgreSQL 17.12
  `2ebebb0be61b` Healthy, schema 6. Chỉ cập nhật service app.
- Đã tái hiện trên Edge và Chrome live v0.5.1. Chọn 5 tệp trong một
  picker tạo 5 hàng. Chọn lần lượt qua **Đổi ảnh** nhận hai lượt một tệp
  và thay preview. Nút chọn nằm trong khối bị ẩn sau khi có preview.
  Asset live khớp source, trang dùng `no-store`.
- `static/index.html`, `static/app.js` và `static/style.css` đưa **Chọn ảnh /
  Thêm ảnh** ra ngoài hai khối ẩn, giữ ảnh đang chờ khi chọn bổ sung,
  hiện dung lượng, nút bỏ ảnh và đặt CTA/tiến độ trên danh sách.
  `app/main.py` đổi phiên bản. Các script kiểm chứng và test frontend
  bao phủ picker nhiều lượt và API lưu lô.
- `scripts/verify_system.py` có 401 pytest PASS, 0 FAIL/ERROR/SKIP.
  Edge/Chrome 63 PASS mỗi trình duyệt. Đúng image triển khai chạy lô
  5/15/20 trên PostgreSQL 17.12 riêng. Một click xử lý đủ 15 request,
  tạo đúng 15 hồ sơ, đối chiếu byte từng ảnh. Retry, khôi phục sau
  refresh/restart, duplicate, Excel 8/7/5 và ba loại OCR PASS.
- Backup `.cache/deployment-backup-20261130T071947Z-da121c31` đã restore,
  chạy lại schema 6 và boot rollback v0.5.1 trên Docker test. READY
  `.cache/deployment-readiness-20261130-143052-9f0c3104.json` được kiểm
  lại khi triển khai. Hậu kiểm giữ nguyên fingerprint 35 hồ sơ,
  SHA-256 của 36 tệp, audit, 30 biên nhận xóa lẻ và 3 biên nhận lô.
- Edge/Chrome tải đúng asset từ IP LAN trên máy chủ, không ghi production
  và không có lỗi console. Log runtime không có dòng ERROR, CRITICAL hoặc
  Traceback tại thời điểm nghiệm thu. Picker nhiều tệp được kiểm bằng
  Playwright FileChooser. Chưa thử phím Ctrl/Shift trong hộp thoại Windows
  bằng tay và chưa thử từ máy/VLAN khác.
- Bằng chứng `.cache/v052-lan-deployment-result.json`, ảnh minh họa
  `.cache/v052-screenshots/{msedge,chrome}/` và hướng dẫn rollback trong
  `docs/REVOCATION.md`. Metadata của rollout tại
  `.cache/rollout-20261130-143150-045b7935/`. Kiểm lại fingerprint,
  backup và READY cho lần triển khai kế tiếp.

## Checkpoint trước — 2026-11-30, v0.5.1 `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `da7067151d9b`, image
  `17c7ba77f6d8`. PostgreSQL 17.12 `2ebebb0be61b` Healthy, schema 6, giữ
  volume và storage bind. Không có migration mới. Workbook live 8/7/5 cột.
- Bỏ số quyết định khỏi trường nghiệp vụ Bổ nhiệm, giữ cột nullable và giá
  trị lịch sử. Ngày ký viết tay đọc chưa chắc vẫn REVIEW. Ngày hiệu lực
  tiếp tục lấy từ Điều 1.
- Hàng đợi dùng chung upload hiện có, có số ảnh, kết quả tổng hợp và nút
  bỏ ảnh/thử lại độc lập. Từng tab có hàng đợi IndexedDB, giới hạn 20 ảnh
  đến 15 MiB/ảnh và hạn 24 giờ, dọn khi mở lại. Tệp gốc cục bộ được giải
  phóng khi lưu thành công. Khi quota/quyền lưu trữ không cho phép, UI báo
  cần giữ tab mở. Trạng thái server ngắn hạn và tra cứu SHA-256 giúp đọc
  hồ sơ đã commit sau khi mất phản hồi hoặc restart.
- 401 pytest PASS, 0 FAIL/ERROR/SKIP trên PostgreSQL 17.12 riêng. Edge và
  Chrome 62 PASS mỗi trình duyệt với API giả lập. Stack thật riêng bằng
  đúng image kiểm thử lô 2/5/20, đã bỏ một ảnh chờ, retry sau timeout,
  restart app và refresh khi chờ/đã hoàn tất. 20 ảnh đều khác SHA. Lô 20
  khoảng 64,1 giây Edge và 50,6 giây Chrome. Peak cgroup app 217,48 MiB.
- Backup mới `.cache/deployment-backup-20261130T062813Z-3be336f5` có 34 hồ
  sơ và 35 file. Restore, schema 6 và boot rollback v0.5.0 PASS trên bản
  sao. READY `.cache/deployment-readiness-20261130-133518-0a4b5fdc.json`
  được kiểm lại trong rollout. Hậu kiểm khớp data/ảnh, audit, 30 biên nhận
  xóa lẻ, 3 biên nhận lô và 2 hồ sơ Bổ nhiệm.
- Edge/Chrome nghiệm thu qua IP LAN từ máy chủ, chỉ đọc production. Hai hồ
  sơ Bổ nhiệm hiện đúng và form còn 7 trường. Chọn 20 ảnh thử ở trình duyệt
  và bỏ một ảnh, 0 ghi production và 0 lỗi console. Chưa nghiệm thu máy/VLAN khác.
- Bằng chứng tổng hợp `.cache/v051-lan-deployment-result.json`. Rollback
  được giữ trong `.cache/rollout-20261130-133551-dea2aa75/`. Kiểm lại
  fingerprint, backup và READY khi rollout phiên bản sau.

## Checkpoint trước — 2026-11-30, v0.5.0 `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `0a05d0a6549d`, image
  `f0c4960d96c3`. Chỉ cập nhật service app. PostgreSQL 17.12 `2ebebb0be61b`
  Healthy, giữ volume, storage bind và publish DB qua loopback. Startup
  áp dụng đúng một marker migration 6, kiểm tra cột ngày và trường Bổ nhiệm PASS.
- Backup `.cache/deployment-backup-20261130T022532Z-90dfaeae` đã restore,
  thử migration 6 và boot rollback v0.4.5 trên PostgreSQL 17.12 riêng.
  Fingerprint vẫn khớp trước rollout. Guard mới
  `.cache/deployment-readiness-20261130-093956-5ac69741.json` PASS và
  được script kiểm tra lại trước khi thay app.
- So khớp dữ liệu sau rollout giữ 32 hồ sơ, 33 file, lifecycle/grade audit,
  29 biên nhận xóa lẻ và 2 biên nhận xóa lô. Excel đúng ba sheet 9/7/5 cột.
  Health, OpenAPI và các bộ lọc PASS. Log app có 0 dòng lỗi nghiêm trọng
  trong cửa sổ nghiệm thu.
- Edge/Chrome truy cập IP LAN từ máy chủ. Tab Bổ nhiệm hiển thị trống đúng
  với 0 hồ sơ Bổ nhiệm tại thời điểm đo. Dùng asset live để kiểm tra hiển thị
  hồ sơ mẫu, giới hạn 20 ảnh, batch hỗn hợp và sửa hồ sơ với API chặn tại
  trình duyệt. Batch OCR thật, lưu và xuất kiểm chứng trên đúng image với
  stack cô lập. Không dùng hồ sơ production để thử ghi/xóa. Chưa nghiệm thu
  từ máy hoặc VLAN khác. Các ô viết tay thiếu bằng chứng giữ REVIEW.
- Rollback app đã boot thử trên schema 6, image `3e2557e8d33a`. Metadata
  rollback của lần rollout nằm trong `.cache/rollout-20261130-094024-59abf597/`.
  Báo cáo tổng hợp `.cache/v050-lan-deployment-result.json`.
  Khi rollout tiếp theo cần kiểm lại fingerprint, backup và READY mới.

## Checkpoint trước — 2026-11-30, v0.5.0 đối chiếu ground truth

- Đã đối chiếu trực tiếp năm lượt xuất hiện của tên trên ảnh số 1, gồm tiêu
  đề, Điều 1, hai lượt ở Điều 2 và một lượt xuống dòng ở Điều 3. Lỗi ở bản
  chép trước đó. OCR Docker giữ đúng chữ in cả năm lượt và extractor lấy
  tên từ Điều 1. Tên nhân sự chính thức và xác nhận sửa tên chưa có bằng
  chứng riêng. Fixture và OCR là hai artifact riêng trong `.cache`.
- Fixture `.cache/v050-appointment-ground-truth.private.json` gắn SHA-256
  của hai ảnh. `scripts/verify_candidate_runtime.py`,
  `scripts/run_grade_browser.py` và `scripts/verify_grade_browser.cjs` dùng
  nhãn này cho acceptance. Image ứng dụng `f0c4960d96c3` giữ nguyên.
- Cả hai số quyết định và ngày ký viết tay vẫn REVIEW. Crop số cho kết quả
  bất đồng, crop riêng tháng trả trống. Lưu giá trị từ ảnh gốc và xuất Excel
  thành công trên stack riêng. Không lấy ngày hiệu lực điền ngày ký.
- Docker API PASS cho hai ảnh thật, workbook 9/7/5 cột, OCR Điều chuyển và
  Nhân viên mới, duplicate, grade, thu hồi/khôi phục và xóa lẻ/lô. Edge và
  Chrome 62 PASS mỗi trình duyệt với API giả lập. Cả hai chạy batch thật
  bốn ảnh thuộc ba loại, một tệp hỏng, và lưu đối chiếu trên PostgreSQL 17 riêng.
- Snapshot mới `.cache/deployment-backup-20261130T022532Z-90dfaeae`
  gồm 32 hồ sơ và 33 file. Restore, migration 6, boot rollback v0.4.5 và
  399 pytest PASS, 0 FAIL/ERROR/SKIP. Guard READY 09:31 giờ Việt Nam và proof
  candidate đều PASS. Production vẫn v0.4.5. Chỉ rollout sau phê duyệt rõ
  ràng và kiểm lại fingerprint/READY ngay trước khi triển khai.
  [Bằng chứng kiểm chứng](SYSTEM_VERIFICATION.md).

## Checkpoint trước — 2026-11-30, v0.5.0 candidate

- Bổ nhiệm dùng lại tab và sheet đã có. Backend phân loại
  `APPOINTMENT_DECISION` và tách Điều 1 bằng `app/appointment_extractor.py`.
  Dữ liệu header được tách riêng, dữ liệu không chắc chắn để trống và REVIEW.
  Migration 6 thêm năm cột nullable, gồm ngày ký và ngày hiệu lực kiểu DATE.
  Chức vụ cũ và SĐT có thể để trống nếu quyết định không ghi.
- Batch trong bước 01 dùng POST một ảnh mỗi lần, tối đa 20 ảnh/lượt, 15 MiB
  và 20 triệu pixel/ảnh. Một tệp lỗi không cản các tệp còn lại. Mỗi hồ sơ
  có thể mở lại qua bước 01 hoặc 04 để chỉnh sửa. Backend đặt semaphore
  trước giải mã và OCR, giữ cơ chế duplicate SHA-256 và khóa khi lưu.
- Hai ảnh Bổ nhiệm tại `Data/` đã chạy trên Docker Linux và PostgreSQL 17
  riêng, đúng loại, đúng Điều 1, chức vụ cũ/mới, cấp bậc và ngày hiệu lực.
  Cả hai cần đối chiếu số quyết định và ngày ký viết tay. Ảnh số 1 có dấu
  ở tên khác mô tả yêu cầu, giữ cách đọc theo ảnh khi kiểm thử. Hai hồ sơ
  đã thử lưu giá trị header đối chiếu trên stack riêng và xuất đúng 9 cột.
- Snapshot `.cache/deployment-backup-20261130T020736Z-fe883e76` có 30 hồ sơ
  và 31 file, đã restore, đối chiếu và chạy migration 6 hai lần trên
  PostgreSQL 17.12 riêng. 399 pytest PASS, 0 FAIL/ERROR/SKIP. Proof API
  `.cache/v050-candidate-proof.json` cho image `f0c4960d96c3`.
- Edge/Chrome 62 PASS mỗi trình duyệt với API giả lập. Chạy thêm Edge và
  Chrome trên Docker Linux + PostgreSQL 17 riêng, batch 5 tệp gồm cả ba loại
  và một tệp hỏng PASS. Proof `.cache/v050-browser-linux-{msedge,chrome}.json`.
- Rollback app v0.4.5 `3e2557e8d33a` xác minh cấu hình/effective user và
  khởi động trên bản restore đã chạy migration 6. Đọc đủ 30 hồ sơ và ảnh.
  Guard kỹ thuật và proof candidate cùng PASS tại 09:16 giờ Việt Nam.
  `.cache/deployment-readiness-20261130-091651-792be4a1.json`.
- LAN vẫn v0.4.5. Chưa áp dụng migration 6 trên production. Cần đối chiếu
  chênh lệch ở tên ảnh số 1 và chốt nghiệm thu phần header. Trước rollout,
  kiểm lại fingerprint và READY. Tạo backup mới nếu có dữ liệu phát sinh.
  [Lệnh kiểm chứng và báo cáo](SYSTEM_VERIFICATION.md).

## Checkpoint trước — 2026-11-30, v0.4.5 `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `c808e26b3172`, image
  `279b1723b932`. PostgreSQL 17.12 `2ebebb0be61b` Healthy, giữ volume,
  storage bind và schema 5. Health, OCR runtime, OpenAPI và Excel ba sheet
  (0/7/5 cột) PASS. Log app có 0 dòng ERROR/CRITICAL/Traceback trong cửa sổ nghiệm thu.
- Snapshot `.cache/deployment-backup-20261130T012926Z-2bd44f05` đã restore và
  thử migration trên PostgreSQL 17.12 cô lập. Fingerprint 29 hồ sơ, SHA-256
  30 file, 29 biên nhận xóa lẻ và 2 biên nhận xóa lô khớp trước/sau. Giữ lại
  bản backup cũ. Nghiệm thu LAN chỉ GET/HEAD và truy vấn chỉ đọc.
- Rollback v0.4.4 `4b95816b0f96` đã kiểm tra cấu hình/effective user và boot
  trên bản restore cô lập, đọc lại 29 hồ sơ và ảnh. READY
  `.cache/deployment-readiness-20261130-083519-c2a5b6e2.json` dùng cho rollout
  app riêng. Metadata rollout ở `.cache/rollout-20261130-083549-ab9ded32/`.
  Lần triển khai sau cần xác minh lại độ mới của backup và READY.
- 389 pytest PASS, 0 FAIL/SKIP. Edge và Chrome 59 PASS mỗi trình duyệt với
  API giả lập. Qua IP LAN từ máy chủ, cả hai hiển thị đề xuất cấp trên hồ sơ cũ
  và yêu cầu xác nhận; đã kiểm tra ở 1366 và 390 px. Chưa nghiệm thu từ VLAN khác.
  API Docker cô lập kiểm chứng OCR, duplicate, lưu/xác nhận cấp bậc, override,
  Thu hồi/Khôi phục, xóa lẻ/lô trên dữ liệu giả lập và Excel.
- Pipeline `employee-spatial-v3` bổ sung xác minh viền nhạt, ứng viên theo ROI,
  anchor chức vụ cho poster chữ nghệ thuật và metadata evidence. Gợi ý cấp
  bậc vẫn hiện khi chức vụ REVIEW và khớp mapping. Các module chính là
  `app/employee_{region,roi_ocr,prominent,candidates,grade}.py`, `app/main.py`
  và `static/app.js`. Bằng chứng rollout tổng hợp ở `.cache/v045-deployment-result.json`.
- Benchmark 9 poster thật giữ tên chính xác 4/9, tăng chức vụ 8/9 → 9/9,
  tăng gợi ý cấp bậc đúng 2/9 → 9/9. Mẫu Điều 1 khớp baseline về cả sáu
  trường và văn bản. Bước tiếp theo là cải thiện dấu ở ca 01 và OCR tên chữ
  nghệ thuật ở ca 02/04; giữ REVIEW khi thiếu bằng chứng. Ca 03 có chức vụ
  khớp nhưng OCR bất đồng, cấp bậc vẫn cần xác nhận. Hồ sơ trùng SHA trả
  snapshot đã lưu. [Benchmark và cách đọc kết quả](EMPLOYEE_OCR_V045.md).
- Lệnh kiểm thử gốc là `.\.venv\Scripts\python.exe scripts\verify_system.py`.
  Lần này dùng runner restore PostgreSQL 17 của `scripts/verify_postgres17_backup.py`
  để kiểm thử thêm rollback image. Xem [báo cáo](SYSTEM_VERIFICATION.md).

## Checkpoint trước — 2026-11-28, v0.4.4 `DEPLOYMENT SUCCESS`

- LAN `http://192.168.2.188:8001` chạy app `a73e8d9cf7b6`, image
  `92969fa81a38`. PostgreSQL 17.12 container `2ebebb0be61b` Healthy, cùng
  volume và storage bind. Migration 5 có đúng một marker. OpenAPI có Thu
  hồi/Khôi phục, xóa lẻ và preview/commit/biên nhận xóa theo lô.
- Snapshot mới lúc 09:38:34 giờ Việt Nam trong
  `.cache/deployment-backup-20261128T023834Z-8fec3fa4`. Sau rollout khớp
  fingerprint 27 hồ sơ (25 hiệu lực, 2 thu hồi) và hai sự kiện thu hồi.
  Kiểm tra riêng SHA-256 của 28 file và fingerprint 26 biên nhận xóa.
- Restore, migration chạy lặp và boot image rollback v0.4.3
  `03cf2db32960` trên PostgreSQL 17 riêng đều PASS. Bản restore giữ đúng
  timestamp/lý do thu hồi, biên nhận, khóa ngoại và index. Toàn bộ 376
  pytest PASS, 0 FAIL/SKIP. READY mới
  `.cache/deployment-readiness-20261128-094106-9823713b.json` đã sử dụng.
- Edge/Chrome qua IP LAN từ máy chủ, phiên vô danh, GET/HEAD: checkbox
  từng hồ sơ và chọn cả trang PASS. Cùng asset LAN, fixture cục bộ 51
  dòng kiểm tra chọn nhiều trang và câu xác nhận, preview giả lập được
  chặn tại trình duyệt. Kiểm thử ghi/xóa chạy trên dữ liệu giả lập ở
  stack cô lập. Chưa xác minh từ máy khác/VLAN khác.
- Image đang chạy xác nhận 100 hồ sơ/lô, TTL 600 giây. Excel ba sheet
  vẫn đúng 0/7/5 cột, OCR runtime giữ fingerprint. Không phát hiện lỗi
  runtime nghiêm trọng trong cửa sổ nghiệm thu. Bằng chứng tổng hợp
  `.cache/bulk-v044-resume-deployment-result.json`.
- Rollback app đã kiểm chứng trong `.cache/bulk-v044-rollback.json`.
  Metadata trước rollout ở `.cache/rollout-20261128-094134-ee32ca90/before.json`.
  Khi rollback app, giữ schema 5 và dữ liệu hiện tại. Backup và READY
  mang tính snapshot, phải kiểm tra độ mới trước rollout sau.

## Checkpoint trước — 2026-11-28, v0.4.4 `BLOCKED_BY_STALE_BACKUP`

- Người dùng đã phê duyệt rollout v0.4.4 trên `192.168.2.188:8001`,
  tối đa 100 hồ sơ đã thu hồi mỗi lô, không đăng nhập. Yêu cầu dừng
  khi guard thất bại.
- Chạy lại `scripts/check_readiness.py --report` với READY
  `.cache/deployment-readiness-20261128-090825-b5908d4b.json`. Kết quả
  `NOT_READY` với lý do `Live decisions differ from backup`.
- Snapshot `.cache/deployment-backup-20261128T020556Z-ed002a4a` có
  27 hồ sơ, 0 hồ sơ đã thu hồi. Production vẫn có 27 hồ sơ nhưng gồm
  25 đang có hiệu lực, 2 đã thu hồi. Cả hai sự kiện `revoke` phát sinh
  sau snapshot. SHA-256 của 28 file vẫn khớp. Có 26 biên nhận xóa đã có
  từ trước. Kiểm tra này chỉ đọc, bằng chứng trong
  `.cache/bulk-v044-approved-preflight-drift.json`.
- Rollout chưa bắt đầu. LAN vẫn v0.4.3, app `dc658a0e4c8a`, PostgreSQL
  container `2ebebb0be61b` Healthy, schema 4. OpenAPI có xóa lẻ và chưa
  có xóa lô. Chưa nghiệm thu v0.4.4 trên Edge/Chrome qua LAN.
- Trước lần rollout tiếp theo, tạo snapshot mới có hai lần thu hồi,
  restore/migrate trên PostgreSQL 17 riêng và kiểm lại rollback/READY
  với snapshot đó. Giữ nguyên các guard. Candidate đã có bằng chứng
  kiểm thử cô lập ở checkpoint dưới.

## Checkpoint trước — 2026-11-28, v0.4.4 `BLOCKED_BY_APPROVAL`

- Candidate v0.4.4 `92969fa81a38` đã kiểm thử. Checkbox đầu bảng chỉ
  chọn trang hiện tại. Chọn toàn bộ kết quả chốt UUID trên server, tối
  đa 100 hồ sơ. Đổi trang, tìm kiếm hoặc lọc sẽ bỏ lựa chọn. Xem
  [thao tác và API theo lô](PERMANENT_DELETE.md).
- Migration 5 thêm bảng giữ phạm vi và biên nhận lô. Mỗi commit kiểm
  đúng các lần thu hồi dưới khóa PostgreSQL và hủy cả lô nếu phạm vi
  đổi. Cơ chế biên nhận và cleanup ảnh của xóa từng hồ sơ được dùng lại.
- PostgreSQL 17.12 Docker riêng đạt 376 pytest PASS, 0 FAIL/SKIP.
  Edge/Chrome đạt 58 PASS mỗi trình duyệt với API giả lập. Edge trên
  stack Docker riêng xác nhận và xóa hai hồ sơ giả lập cùng ảnh. API
  Linux xác minh cả xóa từng hồ sơ và theo lô. [Kết quả](SYSTEM_VERIFICATION.md).
- Backup mới `.cache/deployment-backup-20261128T020556Z-ed002a4a` có
  27 hồ sơ và 28 file. So với mốc trước có 26 biên nhận `DELETED` đã ghi
  nhận trước backup này. Restore, migration và boot image rollback
  v0.4.3 `03cf2db32960` đều PASS trong môi trường riêng.
- `.cache/deployment-readiness-20261128-090825-b5908d4b.json` được xác
  minh, chưa dùng để rollout. Auto-review từ chối lệnh cập nhật
  production vì phạm vi xóa nhiều hồ sơ không đăng nhập cần xác nhận
  rõ cho lần rollout. Health/OpenAPI chỉ đọc xác nhận LAN vẫn v0.4.3,
  PostgreSQL Healthy, chỉ có xóa hẳn từng hồ sơ. Chưa áp dụng migration 5.
- Sau khi có xác nhận triển khai và tool cho phép, đối chiếu lại backup
  hiện tại, lock rollout và READY trước khi đổi service app. Kiểm tra
  Edge/Chrome LAN bằng GET/HEAD và so khớp dữ liệu sau triển khai.

## Checkpoint trước — 2026-11-28, v0.4.3 `SUCCESS`

- Đã triển khai service app `dc658a0e4c8a`, image `86fed0ab2b70`, tag
  Compose mặc định đã đồng bộ. PostgreSQL 17.12 container `2ebebb0be61b`
  Healthy với cùng volume, schema 4. Không phát hiện lỗi runtime nghiêm
  trọng trong thời gian nghiệm thu.
- Chính sách LAN mới cho phép xóa hẳn từng hồ sơ đã thu hồi từ phiên vô
  danh. Hộp thoại và server yêu cầu `XÓA VĨNH VIỄN` và đúng lần thu hồi.
  Audit ghi `ANONYMOUS_LAN`. Xem [thiết kế và API](PERMANENT_DELETE.md).
- 365 pytest PASS, 0 FAIL/SKIP trên PostgreSQL 17.12 Docker riêng. API
  Linux và Edge thực hiện xóa hồ sơ giả lập và ảnh trên stack cô lập.
  Edge/Chrome 55 PASS mỗi trình duyệt ở bộ regression. Edge/Chrome
  dùng URL LAN từ máy chủ chỉ GET/HEAD, xác minh menu+hộp thoại vô danh.
  Chưa kiểm thử từ máy khác hoặc VLAN khác.
- Backup mới `.cache/deployment-backup-20261128T014646Z-0cc4e855`.
  Restore và migration PostgreSQL 17 PASS. So khớp 53 hồ sơ, audit và
  54 file storage sau rollout. Excel 3 sheet, Điều chuyển 7 cột, Nhân
  viên mới 5 cột. Mọi thao tác xóa kiểm thử chạy ngoài production.
- Image rollback v0.4.2 `e3b30d8422bc` boot PASS với DB riêng đã migrate.
  Giữ báo cáo `.cache/permanent-lan-v043-rollback.json` và snapshot ngay
  trước đổi app ở `.cache/rollout-20261128-085000-dfd10da7/before.json`.
  [Báo cáo kiểm chứng](SYSTEM_VERIFICATION.md) liệt kê bằng chứng rollout.
- Rủi ro vận hành: mọi client đến được web đều có quyền xóa và không
  thể quy thao tác cho cá nhân. Kiểm soát phạm vi truy cập LAN. Backup
  có vòng đời riêng và rollback phần mềm không phục hồi hồ sơ đã xóa.
  Worktree thiếu Git metadata nên chưa đối chiếu được qua `git diff`.

## Checkpoint lịch sử — 2026-11-28, Xóa hẳn `BLOCKED_BY_AUTH`

- Source có menu **Xóa hẳn** chỉ trong bộ lọc **Đã thu hồi** khi server
  trả quyền ADMIN. Dialog yêu cầu `XÓA VĨNH VIỄN`. Prototype thiếu xác
  thực/phân quyền server. Provider mặc định trả người dùng vô danh.
- Migration 4 thêm bảng biên nhận và trạng thái dọn ảnh. API khóa hồ sơ,
  kiểm tra lần thu hồi, xóa đúng hồ sơ/audit trong một giao dịch. Cleanup
  chạy sau commit, khóa cùng SHA với upload, giữ ảnh còn tham chiếu và
  trả `202 PENDING` nếu cần retry. Xem [thiết kế và API](PERMANENT_DELETE.md).
- 365 pytest PASS, 0 FAIL, 0 SKIP, gồm 58 bài tích hợp trên PostgreSQL
  17.12 Docker riêng. Edge/Chrome 55 PASS mỗi browser với API giả lập.
  [Báo cáo kiểm chứng](SYSTEM_VERIFICATION.md) có lệnh và vị trí kết quả.
- Restore bản sao backup 2026-11-27 và migration lặp PASS. Đối chiếu
  fingerprint 50 hồ sơ và audit, hash 51 file storage. Test xóa sử dụng
  database giả lập riêng, tách khỏi bản restore. Backup gốc vẫn được giữ.
- LAN GET-only xác nhận v0.4.2, health PostgreSQL/OCR OK, có
  revoke/restore. PostgreSQL 17 Healthy. Chưa rebuild app, migrate
  production, tạo backup mới hay xác minh lại rollback image. `git
  status`/`git diff` không khả dụng vì workspace thiếu Git metadata.
- Bước tiếp theo trước rollout: tích hợp xác thực ADMIN phía server,
  HTTPS, host/origin tin cậy và CSRF theo cơ chế đăng nhập. Chốt chính
  sách giữ biên nhận/backup, chạy nghiệm thu với tài khoản thật trên
  stack giả lập, rồi tạo backup mới và xác minh rollback cho lần rollout.

## Checkpoint mới nhất — 2026-11-27, v0.4.2 SUCCESS

- LAN app `9d6a91f6827e`, image `6688ef8fda92`, DB cũ Healthy schema 3.
  Tag Compose mặc định đã đồng bộ image sau nghiệm thu. Đầu phiên tag này
  chạy v0.3.2 và HTML thiếu ô grade. READY đã dùng.
- Mapping `tmn-grade-v2` tự chọn cấp 5 cho Nhân viên QA - QC và Nhân viên
  giám sát có chức vụ đủ bằng chứng. Xác nhận chính thức vẫn do người dùng.
  Form legacy theo loại NEW_EMPLOYEE có bốn trường.
- Mở rộng mapping đã chuẩn hóa Unicode và xử lý nền vàng/viền trắng/chữ xanh. Sáu poster thật
  đạt tên 3/6, chức vụ 6/6, ngày 6/6. [Báo cáo](EMPLOYEE_OCR_V042.md) ghi
  ca còn REVIEW và fixture D còn thiếu. Năm ảnh đã có hồ sơ cùng SHA.
- 349 pytest PASS với PG17 riêng, 52 Edge và 52 Chrome PASS. API Docker
  với ảnh thật A/B/C và QA - QC tổng hợp PASS. Live Edge/Chrome GET-only.
  Đối chiếu 50 hồ sơ, 36 audit hiệu lực, 51 file ảnh. Proof
  `.cache/v042-release-proof.json`, kết quả `.cache/v042-deployment-result.json`.
- Backup `.cache/deployment-backup-20261127T100245Z-55e45a6e`,
  rollback `.cache/rollout-20261127-171426-4fead6e3/before.json`.
  Restore, migration lặp và rollback boot PG17 PASS. Sau lần đầu hết
  subnet, đã gỡ một mạng rollback test rỗng và chạy lại.

Checkpoint v0.4.1 dưới đây là lịch sử.

## Checkpoint mới nhất — 2026-11-27, v0.4.1 SUCCESS

- Live LAN v0.4.1, app `be2d224ac840`, image `740ba5a8340d`, PostgreSQL
  17.12 Healthy schema 3. Rollout một lần chỉ app, lưu bằng chứng tại
  `.cache/prominent-deployment-result.json`. Đã đối chiếu 44 hồ sơ/35 audit
  hiệu lực/45 file ảnh. LAN Edge chỉ GET trên máy chủ.
- Fixture đầy đủ đã có trong Data, SHA và ground truth riêng theo
  [báo cáo poster](PROMINENT_POSTER_OCR.md). Candidate trên Docker Linux
  nhận đúng chức vụ và grade SUGGESTED. Tên nghệ thuật còn REVIEW. Ngày
  gia nhập null. Phân loại, bốn poster cũ và sáu trường Điều 1 qua benchmark.
- Có một hồ sơ cũ trùng SHA với fixture. Upload lại mở hồ sơ đó. Khi cần,
  đối chiếu và sửa thông tin bằng UI, hoặc kiểm chứng OCR qua DB riêng.
- 338 pytest PASS/0 FAIL/SKIP trên PG17 riêng, restore/migration/rollback
  boot PASS. Chạy lại kiểm chứng private bằng
  `scripts/verify_candidate_runtime.py --image <candidate> --prominent-poster --report .cache/<new>.json`.
- Backup `.cache/deployment-backup-20261127T093729Z-da1cceff`, thông tin
  rollback `.cache/rollout-20261127-164217-3f4aee02/before.json`. READY đã dùng.
  Lượt thử rollback đầu chạm giới hạn address pool Docker. Đã kiểm tra và gỡ
  một mạng browser test riêng rỗng, rồi thử lại đạt. Các volume test còn trên host.

Checkpoint v0.4.0 dưới đây là lịch sử.

## Checkpoint mới nhất — 2026-11-27, v0.4.0 cấp bậc Nhân viên mới SUCCESS

- Source baseline là v0.3.3 nhưng kiểm tra Docker đầu phiên trả v0.3.2; không dựa
  vào checkpoint cũ để coi live đã mới. Không có Git repository: git status/diff
  không khả dụng; snapshot86 file tại `.cache/grade-baseline-20261127` dùng đối
  chiếu. Skills OCR/QA/PostgreSQL/modern-web đã đọc, không sửa skills.
- `employee_grade.py` mapping `tmn-grade-v1` độc lập OCR: cụm cụ thể trước tổng
  quát, ranh giới từ/role đầu chức vụ, mâu thuẫn/thiếu bằng chứng → REVIEW;
  không fuzzy, không đoán dấu/tên, không dùng thiết kế poster. OCR chỉ đề xuất
  khi ROI và chức vụ đủ bằng chứng; CONFIRMED chỉ từ hành động người dùng.
- NEW_EMPLOYEE có đúng4 trường. Chức vụ sửa cập nhật preview; cấp MANUAL giữ lại
  nhưng cần xác nhận lại khi chức vụ đổi. Xác nhận trên form rồi Lưu mới commit.
  Có lưu draft REVIEW; trường PATCH bỏ qua không bị xóa. History8 cột, grade badge,
  ảnh gốc/ROI, mobile1 cột, luồng01→02→03→04. Không thêm filter cấp tùy chọn.
- Migration3:5 cột nullable + grade audit riêng, enum CHECK; không backfill.
  Server không nhận grade_status/source từ client. Grade/title edit + audit cùng
  transaction/khóa hàng; actor NULL. Thu hồi khóa chỉnh sửa, không đổi SHA/ảnh/OCR.
- Excel3 sheet: Bổ nhiệm trống/Điều chuyển7/Nhân viên mới5; TSV7/5 tương ứng.
  Grade chưa CONFIRMED không xuất chính thức. Legacy grade NULL phải được người
  dùng kiểm tra/xác nhận; xem preview không tự ghi database.
- Baseline253 pytest PASS; full mới321 PASS/0 FAIL/ERROR/SKIP trên PG17.12 riêng
  (276 unit/regression +45 integration), gồm restore/migrate idempotent và boot
  rollback trên bản sao. Edge49/Chrome49 frontend PASS mỗi browser, API mock;
  E2E Edge158/API Linux/PG17 thật trên stack riêng cũng PASS: upload/OCR/grade/
  confirm/manual/audit/history8/Excel5/revoke/restore/duplicate/ảnh. Targeted69
  PASS, compileall/pip check/PS5.1 parse PASS. Không cộng lượt chạy lặp vào tổng.
- 5 ảnh thật được OCR riêng trên Windows/Linux, không upload production.4 poster
  giữ cùng12 giá trị giữa OS, tên2/4/chức vụ4/4/ngày4/4, tất cả vẫn REVIEW. Parser,
  general OCR, classifier, extractor, ROI/ranking và document_processing có SHA
  nguyên như snapshot; Điều1 không đổi. Đây chưa phải corpus accuracy tổng quát.
- Backup mới `.cache/deployment-backup-20261127T083142Z-5bfc96d3`:43 hồ sơ,
  35 lifecycle audit,44 file/43 ảnh tham chiếu verified. Dump SHA
  `9f082d0eee7fe37b3c1811388fb8ac9677a1f660dbfc6d746ffe4d2e91234495`.
  Không ghi đè backup cũ. Runtime rollback `.cache/grade-rollback-runtime.json`
  PASS; private PG17 restore/migrate/rollback boot report
  `.cache/system-verification-7c980be0fa5b42a58f4d3eb75d891549/summary.json` PASS.
  Lượt chốt source cuối sau rollout cũng321 PASS/0 FAIL/SKIP, có restore/migrate/
  boot rollback: `.cache/system-verification-9f0a2bbd385b4ce78fe579f1bd10c887`;
  manifest backup trỏ report này. Lỗi address pool trung gian xảy ra trước pytest.
- Rollout duy nhất thành công qua `deploy_revocation.ps1 -CandidateProof`, lock
  độc quyền + backup/readiness/image guard. App hiện image
  `sha256:7b86690ef1ecae8dfb15f25b33a7cc862477786e85784758ea713f269b448c02`,
  container `1aa1b9baff8b` (lấy full ID trong report). DB cũ `2ebebb0be61b` và
  volume giữ nguyên, Healthy17.12. Schema3, health0.4.0/OCR runtime certified.
- Acceptance `.cache/grade-deployment-result.json` SUCCESS:43 hồ sơ/35 audit/
  44 file nguyên fingerprint/hash; tất cả grade legacy vẫn NULL, grade audit0.
  Không ghi/chèn/thu hồi fake hoặc hồ sơ thật trên production. Live Edge/Chrome
  qua URL LAN chỉ GET/SELECT:4 fields/ROI/focus/assets200/no JS errors. Chỉ từ
  máy chủ, chưa xác minh lại máy khác/VLAN. Không có severe runtime errors.
- Bằng chứng: `grade-candidate-proof-final.json`, `grade-real-browser-acceptance.json`,
  `grade-live-ui-final.json`, `grade-live-ui-chrome.json` trong `.cache`.
  Screenshots trước: `grade-ui-before-{desktop,mobile}.png`; sau E2E thật:
  `.cache/grade-browser-a7e376e76e024544bb33b0f6d6f4c590/{desktop,tablet,mobile}.png`.
  Chỉ fixture giả lập, không ảnh nhân sự trong docs/Git.
- Các lỗi trung gian đã phân biệt:2 assertions cũ schema/Excel được cập nhật;
  Docker Desktop internal network không phục vụ host browser → stack test dùng
  bridge riêng, app bind127.0.0.1 và DB không publish; không nới guard production.
  Probe LAN crop đầu chọn legacy fake không có ROI; chọn fake đã verified ROI và
  chạy lại đạt. Nhãn report check_deployment cũ ghi2/4 dù assertions đúng3/5;
  đã đổi lấy schema/header thực và nghiệm thu lại. READY đã tiêu thụ, không dùng
  lại; thay đổi report sau rollout không làm đổi package/image đang chạy.

### Tiếp tục và giới hạn

- Đọc [EMPLOYEE_GRADE.md](EMPLOYEE_GRADE.md) để dùng/mapping/API/backup/rollback
  và danh sách file. Test: `.\.venv\Scripts\python.exe scripts/verify_system.py`;
  browser `node --test tests/frontend.test.cjs`, BROWSER_CHANNEL=msedge/chrome.
  NODE_PATH bundled theo mục môi trường bên dưới nếu chưa npm install.
  Thử E2E thật: `scripts/run_grade_browser.py --image <candidate> --report .cache/<new>.json`.
- Dùng ứng dụng đã chạy: mở `http://192.168.2.188:8001`, tải lại trang. Không chạy
  compose --build tùy tiện với DB có dữ liệu. Nâng tiếp phải backup/PG17 test/
  rollback/READY/candidate proof mới, không tái sử dụng READY của phiên này.
- Rollback giữ schema cộng thêm, chỉ quay image app. Metadata an toàn tại
  `.cache/rollout-20261127-155436-05e4c11c/before.json`; tag trước deploy
  `ocr-quyet-dinh:before-revocation-20261127-155436-05e4c11c`. Không restore đè
  DB hoặc drop cột. Commit image có ENV runtime: giữ local, không push.
- Chưa auth/HTTPS hoặc audit có danh tính; chỉ nội bộ. Hai tên OCR chưa exact vẫn
  cần đối chiếu thủ công. Chưa thêm backfill/filter cấp; không tự làm ở phiên mới.
- Docker nhiều mạng test giữ lại đã chạm giới hạn address pool ở lượt chốt thêm;
  chỉ gỡ đúng mạng không endpoint của lượt browser test thất bại trong phiên này,
  giữ container/volume/dữ liệu. Không prune diện rộng. Nếu cần kiểm thử thêm,
  kiểm kê mạng test riêng trước; không đụng network/volume production.
- Lỗi Codex CLI “Could not find home directory” giữ là vấn đề lịch sử chưa xác
  minh đã khắc phục; không được coi pytest/Docker PASS là kiểm chứng CLI.
- Tra cứu npm modern-web-guidance bị automatic approval review từ chối tải/chạy
  mã bên thứ ba chưa xác minh. Dùng tài liệu MDN select/status/grid; không gán
  guide ID hoặc tuyên bố đã retrieve guide. Không sửa skill cũ.

Checkpoint v0.3.3 và các giai đoạn dưới đây là lịch sử được giữ nguyên.

## Checkpoint mới nhất — 2026-11-21, v0.3.3 SUCCESS; tên còn REVIEW

- Hoàn tất CONTINUE ranking/model/runtime/deployment. Đọc [CANDIDATE_RANKING.md](CANDIDATE_RANKING.md) trước khi tiếp tục; file này phân biệt lịch sử v0.3.2 với trạng thái hiện hành. Không reset source. Workspace vẫn không có Git repository; danh sách thay đổi đối chiếu snapshot, không giả Git diff25 file. Skills giữ nguyên.
- Ranking chuyển sang whole-field spatial provenance/normalized confidence/consensus, không language/source priority tuyệt đối;0/-1/null/NaN/invalid được xử lý, weak/unknown không thắng nhờ source. Có model ROI giống nhau giữa Windows/Linux, tối đa6 calls/20s. Model/version/hash Docker được kiểm tại build/startup, source/READY bao gồm model và manifest. General OCR/Điều1/schema/Compose không sửa.
- Linux trước v0.3.2: tên1/4/chức vụ3/4/ngày4/4; sau:2/4/4/4/4/4. Windows sau giống cả4 output, ROI pixel SHA khớp. Missing0/12/leakage0/4/REVIEW4/4; hai tên ca01/04 chưa exact theo nhãn, không đoán dấu. Ca01 từ giữa ảnh khác prompt; ca04 cần chủ dữ liệu đối chiếu cách viết. Benchmark `.cache/ranking-benchmark-summary.json`; không p95/FPR hoặc claim accuracy tổng quát từ N4.
- Full cuối **253 PASS/0 FAIL/ERROR/SKIP** trên PostgreSQL17.12 riêng, `.cache/system-verification-d42a3cd8970a4ab79bfc93a349bcce27` (212 unit/regression+41 integration PG; OCR stubs và engine accuracy tách rõ). Edge45/Chrome45 PASS mỗi browser; PS5.1/compileall/pip check PASS. Còn TestClient warning. Candidate Linux API/OCR/lifecycle/duplicate/ảnh/XLSX3/openpyxl thật chạy ở DB/storage mới, proof `.cache/ranking-candidate-proof-final.json`, package bytes/source/image khớp, private containers stopped/volumes retained.
- Backup mới `.cache/deployment-backup-20261121T070843Z-8815af77`:38 hồ sơ/35 audit/39 file storage,38 ảnh tham chiếu verified. Dump SHA `799fe1e56fc0d89bdb56ad02fdde595732638dbd5b6a32e2a50bde07653dd229`. Restore/migration idempotent/rollback boot riêng PASS. Không migration mới, không restore/reset production.
- **Deployment SUCCESS** `.cache/ranking-deployment-result.json`: app417083f553c2, image`sha256:8e771b7e5fdcf2fe08757be8ea7b5ae9ec52d9a9f09971ec2baefa55cfff3808`, health0.3.3/runtime fingerprint6e7a4adabe40 verified. DB2ebebb0be61b17.12 Healthy/volume giữ nguyên; LAN URL không đổi. Từ CONTINUE không thêm/sửa test record hoặc audit production: đúng38 hồ sơ/35 audit/39 file/15 revoked. Bốn fake của hai rollout v0.3.2 trước đó được giữ nguyên.
- Production nghiệm thu **GET/SELECT only**: `.cache/deployment-check-after-972a0b9485a3426daeca470aff5384f4.json`, toàn bộ fingerprint/file hash giữ nguyên, filters/Excel3(7+4 cột) PASS; không POST UUID giả trong live check. OpenAPI/crop viewer/focus/workflow01–04/assets/console PASS `.cache/ranking-live-ui.json`, screenshot chỉ fake record.0 severe runtime errors, không claim máy khác/VLAN.
- Rollout metadata `.cache/rollout-20261121-142402-3cf925b7`, giữ rollback image local/ENV private. Guard vẫn chặn rollback mù khi có dữ liệu/lifecycle: review compatibility trên bản sao, fix forward hoặc quy trình rollback đã được duyệt, không xóa volume/restore đè DB. `.cache/ranking-ready.json` đã stale sau rollout, không tái dùng.
- Kiểm kê41 file (bao gồm công việc giữ lại từ trước) tại `.cache/ranking-file-audit.json`; parser.py/ocr.py/schema_migrations.py byte-identical với snapshot trước ROI. Image thật xác minh không chứa.cache/scripts/Data/.env. ACL đã áp dụng31 artifact benchmark/ground truth; Set-Acl backup từng báo lỗi nhưng kiểm tra chỉ đọc toàn bộ50 node sau đó xác nhận private ACL,0 node chưa kiểm tra/0 Allow ngoài nhóm tin cậy (`.cache/ranking-backup-acl-verification.json`). Giữ report lỗi lịch sử, không force ownership. Không ghi raw OCR/PII vào docs/log công khai.
- Quan trọng khi thử lại: **duplicate SHA trả hồ sơ cũ, không OCR lại**; không tự reclassify/sửa hồ sơ thật đã lưu. Model mới chỉ áp dụng khi luồng OCR thực sự chạy. Review ảnh gốc/crop và sửa/xác nhận thủ công theo quy trình được phép. Tên hai ca chưa giải quyết hoàn toàn cần nhãn/ảnh nguồn tốt hơn, rồi benchmark holdout; không thêm name dictionary hoặc đổi engine tự động.
- Files chính: app employee_candidates/employee_roi_ocr/ocr_runtime/manifest/main; ocr_models+Dockerfile/requirements; tests candidate/runtime/proof/spatial/integration; scripts compare_ocr_environments/verify_candidate_runtime/check_candidate_proof/check_readiness/check_deployment/deploy_revocation; frontend/ROI tools từ giai đoạn trước giữ lại. Danh sách đủ và phân loại package/tests/debug ở CANDIDATE_RANKING.md.
- Resume: AGENTS→checkpoint này→CANDIDATE_RANKING; kiểm health/version/runtime và yêu cầu mới, không chạy lại rollout cũ hoặc toàn bộ backlog. Test `.\.venv\Scripts\python.exe scripts/verify_system.py`; runtime `docker compose exec -T app python -m app.ocr_runtime --verify`. Lần deploy sau cần backup/rollback/PG17/candidate proof/READY mới, dùng `deploy_revocation.ps1 -CandidateProof` để live acceptance chỉ đọc. Không dùng deploy_workspace mặc định tạo fake production nếu vẫn giữ ràng buộc CONTINUE.

## Lịch sử trước nghiệm thu — candidate ranking và Windows/Linux

- Yêu cầu CONTINUE tại thời điểm checkpoint này: giữ source đã sửa; không tạo thêm hồ sơ test hoặc sửa dữ liệu production để thử nghiệm. Chưa deploy khi ghi checkpoint lịch sử này; kết quả hoàn tất ở trên.
- Live hiện v0.3.2, report `.cache/deployment-result-20261121-110118-ad22a2ca.json` SUCCESS trước yêu cầu mới. App690a3a369000/image08b2af2e95e7; DB2ebebb0be61b Healthy17.12/volume giữ nguyên. Audit chỉ đọc `.cache/employee-ranking-pre-continue-audit.json`:38 hồ sơ/35 audit/15 revoked;36 hồ sơ/29 audit/37 file của backup mới nhất bảo toàn. Hai rollout trước đã thêm4 fake retained revoked tổng cộng; không thêm nữa theo yêu cầu tiếp nối.
- Backup mới nhất `.cache/deployment-backup-20261121T035932Z-acce63a0`:36 hồ sơ/37 file/29 audit, dump SHA d015bb6f5e1d6c82a4ff0478789f1f349b07edd1b37a2e363c47f24421f78b38. Restore/migration PG17/rollback boot +209 pytest PASS/0 FAIL/SKIP tại `.cache/system-verification-06d2c1e26e38412b8d2cf251ac4a7b00`; Edge45/Chrome45 PASS. Backup/READY này đã cũ sau rollout, cần mới trước lần triển khai tiếp.
- Module mới employee_region/employee_roi_ocr đã tách khung, kiểm tra token trong ROI, bounded retry và REVIEW từng trường; xem EMPLOYEE_ROI_OCR.md. Không sửa parser.py/ocr.py Điều1, schema hoặc dependency. Source trước nhiệm vụ ROI ở `.cache/employee-roi-source-before`; workspace không có Git repository, không reset/init. `.dockerignore` bỏ.cache và Dockerfile chỉ COPY app/static, debug scripts không vào image.
- Bốn ảnh thật đều có; nhãn gốc/fields/candidates chỉ private.cache. Windows cuối: tên2/4, chức vụ3/4, ngày4/4; thiếu0/12, leakage0/4, REVIEW4/4. Docker khác Windows, cần chốt lại benchmark sau ranking mới; không suy Windows thành Linux. Case01 từ giữa tên trên ảnh khác prompt, case04 cách viết tên cần chủ dữ liệu đối chiếu; không tự sửa dấu.
- Root cause tiếp theo: native-source priority còn đứng trước chất lượng field, confidence null/-1/NaN/chữ chưa được chuẩn hóa an toàn. Sửa confidence0 đã có regression, nhưng CONTINUE yêu cầu không ưu tiên tuyệt đối language/source, đối chiếu traineddata/hash/version/preprocessing và thử toàn bộ confidence bất thường. Giữ conflict REVIEW, không chỉ hạ ngưỡng.
- Việc tiếp: kiểm kê engine/model/settings thực tế; thiết kế ranking theo bằng chứng toàn field; benchmark cùng ảnh trên host/Docker; full tests PG17 riêng; backup/rollback mới; deploy chỉ sau nghiệm thu staging và live chỉ đọc. Không dùng deploy_workspace mặc định tạo fake production trong nhiệm vụ CONTINUE.

## Checkpoint mới nhất — 2026-11-21, workflow/classification v0.3.1 SUCCESS

- Đã hoàn tất yêu cầu sửa UI/classification, deploy thật. Xem [UI_CLASSIFICATION_FIX.md](UI_CLASSIFICATION_FIX.md) cho root cause từng lỗi/screenshot/test/deployment. DOM thật01 upload→02 classification→03 result/save→04 history cuối; không CSS order. Header/stats gọn, typed forms/state machine10 trạng thái, reset ID/fields/source/lifecycle ảnh mới, no UNKNOWN+SUCCESS/default transfer, hash asset query/no-store HTML.
- Poster Data/chao_mung.png đã NEW_EMPLOYEE trên Windows/Docker/DB trước sửa và fresh browser hiển thị đúng3 field, không tái hiện UNKNOWN từ mẫu/profile này. Đã tái hiện/fix state/default-type/SUCCESS contradiction bằng tests; fix riêng bbox replacing title bằng conservative combined evidence. Không đổi thuật toán Điều1, Tesseract hoặc employee extractor/schema; SHA parser/OCR giữ nguyên.
- Baseline180 pytest PASS; sau sửa **186 PASS/0 FAIL/ERROR/SKIP private PG17.12**, restore/idempotent migration/rollback boot. Lượt trước185 PASS/1 FAIL child.pid3s, rerun tuần tự186 PASS, không bỏ guard. **Edge43 và Chrome43 PASS**;4 viewport và typed/review screenshots giả lập. Còn TestClient warning.
- Backup mới `.cache/deployment-backup-20261121T024931Z-5c7b10e8`:21 hồ sơ/17 audit/22 file (21 ảnh+placeholder), SHA dump186a0f9afaddb385fdf8c4f42094cb80cf065d9393a918b9249c3cdee5ae2e48. PG17 proof `.cache/system-verification-e4590940ee9c480b81e42bd00ce67121`; READY `.cache/workflow-fix-ready-20261121.json` dùng trước deploy, nay stale. Snapshot source `.cache/ui-classification-fix-source-20261121`.
- **SUCCESS** `.cache/deployment-result-20261121-095957-12e56ca4.json`. App d22f473bc821/image`sha256:e23334e0f1643de5e667730ae88f87c4abf5f335abebfcb0e7b1f8c46d37aaec`; health LAN200/v0.3.1. DB2ebebb0be61b/volume ocr_quyet_dinh_pg_data giữ nguyên, Healthy17.12. Pipeline realAPI/fake lifecycle/Excel3/workflow asset state/real-image readonly probes PASS, zero severe runtime errors.
- Independent audit `.cache/workflow-fix-final-audit.json` PASS:21 business records/17 audit/22 file cũ giữ fingerprint. Thêm2 fake retained revoked, hiện23 hồ sơ/23 audit/11 revoked; XLSX12 Điều chuyển eligible/0 nhân viên mới. Không thử revoke/restore hoặc tự reclassify hồ sơ thật. Poster thật đã revoked trước rollout và vẫn giữ nguyên metadata anchors-v1/revoked.
- Live Edge readonly audit `.cache/workflow-live-after.json`: DOM01–04, upload y164 thay969 ở1366×768, CSS/JS200/versioned, no-store,0 console errors, actual persisted poster đúng3 fields. Real-image probe mới `.cache/workflow-samples-deployed-763a6aab43a7478cbd7a7a1f5e9d38b9`: anh.jpg TRANSFER/CONFIRMED~1.51s parser unchanged; chao_mung.png NEW_EMPLOYEE/CONFIRMED~0.84s; private probe stopped, raw OCR chỉ.cache.
- Rollback image latest `ocr-quyet-dinh:before-revocation-20261121-100012-3cec8a4b`, IDb143854081469c1bc1aadd129c968744caf16f22568266ac6dae304422eef22d, giữ local/provenance/ENV/config guard. Không auto rollback qua data guard, không downgrade/restore đè DB; cần review compatibility/fix forward nếu có dữ liệu mới. Không dùng tag v0.2 cho instance có nhân viên mới.
- Files: static/index.html/style.css/app.js; app/main.py/document_classifier.py; tests/frontend.test.cjs/test_document_classifier.py/test_system_integration.py; scripts/deploy_workspace.ps1 và mới audit_workflow_ui.cjs/verify_workflow_samples.py; README/docs. Không skills/requirements/Compose/firewall/database schema changes.
- Việc còn: dấu OCR họ tên/chức vụ poster thật chưa đúng hoàn toàn, cần đối chiếu/ground truth và cải thiện OCR riêng có benchmark; không hardcode/suy dấu. Verified legacy thiếu type phải review, không tự reset trường đã xác minh. Auth/HTTPS/DNS/remote-VLAN tests vẫn chưa có. Reload web; resume từ checkpoint này, không chạy lại READY/rollout cũ.

## Lịch sử trước rollout — sửa workflow/classification v0.3.1, READY

- Yêu cầu mới buộc DOM01 Upload→02 Classification→03 Result→04 History cuối; reset state, typed forms, assets cache và classification đúng. Đọc [UI_CLASSIFICATION_FIX.md](UI_CLASSIFICATION_FIX.md) cho root cause/bằng chứng. Snapshot source trước sửa `.cache/ui-classification-fix-source-20261121`.
- Source đã sửa,186 pytest PASS test cluster riêng và PG17.12 riêng; final Edge43 PASS, Chrome final đang chạy. Lượt PG17 trước có1 timing failure test child.pid3s, giữ report cũ và rerun tuần tự186 PASS, không bỏ guard. Parser/OCR SHA unchanged, không schema migration mới.
- Data/chao_mung.png nay có thật, đã NEW_EMPLOYEE trên Windows/Docker và DB trước sửa; fresh browser trước sửa cũng đúng3 field. Không quy kết lỗi người dùng riêng cho classifier. Lỗi state/default transfer/SUCCESS gate tái hiện bằng tests; geometry replacement bug có regression riêng. OCR dấu trong tên/chức vụ thật còn cần đối chiếu, không tự sửa.
- Backup mới21 hồ sơ/22 file `.cache/deployment-backup-20261121T024931Z-5c7b10e8`, rollback proof `.cache/workflow-fix-rollback.json` + runtime, PG17 verify `.cache/system-verification-e4590940ee9c480b81e42bd00ce67121`, READY `.cache/workflow-fix-ready-20261121.json`. Chưa production SUCCESS cho v0.3.1; app v0.3.0 vẫn chạy tại checkpoint này.
- Bước tiếp: chờ final Chrome PASS rồi deploy_workspace với READY/backup trên; pipeline phải nghiệm thu workflow/asset cache/typed form và hai ảnh thật readonly probe. Không sửa hồ sơ thật/restore/revoke poster thật để test; không xóa DB/volume/storage. Cập nhật checkpoint sau report thực.

## Checkpoint mới nhất — 2026-11-21, OCR Workspace v0.3 SUCCESS

- Đã thực hiện MASTER TASK dashboard/classifier/nhân viên mới/Excel3 và deploy thật. Checkpoint v0.2 bên dưới là lịch sử; không tiếp tục rollout bằng READY cũ. Đọc [OCR_WORKSPACE.md](OCR_WORKSPACE.md) cho kiến trúc/schema/API/QA/rollback. Skills giữ nguyên, workspace chưa là Git repository.
- Luồng nguyên bản → Tesseract một lần → classifier → đúng một extractor → PostgreSQL. Giữ SHA parser/OCR Điều1; nhân viên mới3 trường; UNKNOWN/REVIEW/manual confirmation, không mặc định transfer/không tự xuất Excel. Không Email nghiệp vụ. Soft delete/duplicate giữ nguyên semantics.
- Migration2 cộng thêm5 cột metadata/date và index, backfill có bằng chứng; không đổi dữ liệu/timestamps/JSON/SHA/lifecycle/audit cũ. XLSX3 sheet: Bổ nhiệm trống/Điều chuyển7/Nhân viên mới4; native dates/phone strings. Copy theo loại7/4.
- Dashboard sidebar/stats API thật, loại/hiệu lực độc lập, responsive/menu/form theo loại/viewer zoom/fit/pan; giữ upload/drop/Ctrl+V/native dialogs/revoke/restore. Không auth giả hoặc đổi firewall.
- Baseline chạy lại141 PASS private PG18. Suite mới **180 PASS/0 FAIL/ERROR/SKIP private PG17.12**, rollback boot thật PASS; Edge157/Chrome157 **31 PASS mỗi browser** và4 kích thước screenshot fixture giả lập. PS5.1 parse/compileall/pip check PASS. Một lượt pytest gặp ACL TEMP21 setup errors; rerun basetemp workspace68 PASS. Còn TestClient deprecation warning.
- Data/anh.jpg thật:6 trường đối chiếu ảnh đúng riêng mẫu/parser trước-sau bằng nhau, ~1.94s/~164MiB sampled. Poster local giả lập ~0.46s/~112MiB, chức vụ OCR sai → REVIEW. Không poster thật, chưa corpus CER/WER/accuracy; OCR output chỉ private `.cache`.
- Backup mới `.cache/deployment-backup-20261121T020157Z-566e9d54`: **18 hồ sơ/19 file (18 ảnh+placeholder)/10 audit**, dump SHA256 `914b0eb9e9ecc6bf4fcc6adecd907ae7bfef8db2ddd4a3840018bd763c55bec2`. Restore/migrate PG17.12/rollback boot riêng PASS, giữ backup cũ.
- Deployment **SUCCESS** `.cache/deployment-result-20261121-091616-f9dbc133.json`. App `1adc8b63595e`, image `sha256:6f3918397d8d729c0955c2b7e5071177f59786d03f2d2daac9048400ee8b75d8`. DB `2ebebb0be61b` Healthy/container/volume không đổi; LAN health200/v0.3.0, OpenAPI classify/revoke/restore/statistics. Browser LAN máy chủ thao tác fake lifecycle PASS, không remote/VLAN claim.
- Audit độc lập `.cache/workspace-final-audit-20261121.json` PASS:18 business records/10 audit/19 files cũ giữ fingerprint. Thêm đúng2 fake retained revoked, hiện20 hồ sơ/16 audit/8 revoked. XLSX LAN3sheet/Điều chuyển12 hàng eligible/Nhân viên mới0 vì fake revoked; zero severe runtime lines. Không thử trên hồ sơ nhân sự.
- File chính: app/document_classifier.py,new_employee_extractor.py,document_processing.py,main.py,db.py,schema_migrations.py,excel.py; static/index.html/style.css/app.js; tests typed/Excel/integration/browser; scripts benchmark/backup/PG17/readiness/deploy_workspace/accept_workspace_employee/check_workspace_lan/audit_workspace; README/docs.
- Source snapshot cũ `.cache/workspace-upgrade-source-20261121T084410`. Rollback image/metadata giữ local (có thể chứa ENV); không push/share. Rollback v0.2 không hiểu nhân viên mới: không bỏ data guard hoặc quay image mù sau phát sinh dữ liệu. Ưu tiên fix forward/IT review compatibility trên bản sao; không downgrade schema/reset/restore đè production.
- Việc tiếp theo: poster thật được phép/ground truth/confidence calibration; auth/HTTPS/DNS nội bộ; máy/VLAN IT phê duyệt; backup ngoại vi. Chưa thêm Bổ nhiệm khi thiếu đặc tả.
- Test local: `.\.venv\Scripts\python.exe scripts/verify_system.py`; benchmark không DB `scripts/benchmark_workspace.py`; browser `npm.cmd run test:frontend` với BROWSER_CHANNEL=msedge/chrome. PG17 riêng `scripts/verify_postgres17_backup.py --backup <backup-mới>`. Deploy lần sau cần backup/rollback/READY **mới**, rồi PS5.1 `scripts/deploy_workspace.ps1 -Readiness <READY-mới> -Backup <backup-mới>`; READY cũ stale.

Resume: đọc AGENTS → checkpoint này → OCR_WORKSPACE.md → xác minh health/version/source và yêu cầu mới. Không tự chạy toàn bộ backlog hoặc deploy lại. Lịch sử từ18/11 bên dưới không thay thế checkpoint này.

Cập nhật/xác minh: **2026-11-18 14:31 +0700 — deployment đã nghiệm thu thật**. Workspace: `D:\OCR_Quyet_Dinh`.
Tài liệu này chứa trạng thái để tiếp tục công việc, không chứa dữ liệu nhân sự hoặc log runtime.

### Checkpoint triển khai đang tiếp tục — rollback/backup thật đã kiểm chứng

- Đã đọc yêu cầu CONTINUE đính kèm. Git diff/status không khả dụng vì workspace chưa là repository; không reset/revert/init, không ghi đè dữ liệu/ảnh/backup cũ. Source app/static/Compose/Dockerfile nghiệp vụ không sửa trong lượt này.
- Root cause Desktop port/mount và bằng chứng A/B/runtime, UID0/GID0, private boot, SHA backup mới và quy trình recovery ở [ROLLBACK_READINESS.md](ROLLBACK_READINESS.md). Không tự coi User null/empty giống nhau hoặc bỏ guard. Image private probe phải được override operational Desktop labels để không tái dùng bind production; runtime phân biệt placeholder với actual endpoint, vẫn kiểm internal network/docker port.
- Backup mới đúng **.cache/deployment-backup-20261118T043724Z-02678a7c/**:17 documents/18 files; archive SHA83c1b37c404b50a0b8096605858fb74ec559756101f62f3ff72559ee9e64663e. Restore/migrate PostgreSQL17.12/private old-app boot đã PASS. Lượt139/139 artifact .cache/system-verification-b39f7767e970418f82ca3a9480786c16/, app/DB test dừng/volume giữ. Đang chạy lại full regression sau sửa native stderr exit-code; chỉ dùng manifest/summary/JUnit cuối đã quan sát, chưa suy kết quả.
- Lần deploy141048 FAILED vì PS5.1 native progress stderr bị coi RemoteException; app được trả về bản cũ, DB vẫn Healthy/schema cũ17 hồ sơ, chưa có synthetic record. App hiện source96d70bebffb6/imagec22c96409d9b; readiness nguồn e61b cũ đã stale. Đã thêm Invoke-LoggedNativeCommand và tests exit0/7 thật; chuẩn bị lại snapshot/proof/readiness trước retry, không bỏ gate.
- Snapshot mới **.cache/rollback-ready-retry-20261118.json**, imagebb299a68aaf1039c3774786e479e4045567f283e215a0e72daa2ee743ce8a0ca, runtime proof .cache/rollback-runtime-retry-20261118.json. Không dùng source container ID cũ để deploy. Chưa báo deployment SUCCESS ở checkpoint này.
- Thêm FileShare.None operation lock (nested/cross-process được kiểm), READY immutable/revalidation theo source IDs/backup/core source hash và legacy-process check; complete/deploy yêu cầu READY, recheck freshness ngay trước rebuild. Node/Edge preflight PASS157.0.4341.60. Chuỗi có API/Edge LAN/fake soft-delete/XLSX/TSV RAM acceptance; actor NULL, fake giữ revoked, không xóa ảnh.
- Runtime/debug artifacts chỉ trong .cache/log private, không raw ENV/Cmd values/PHI trong docs. Docker escalation tạm thất bại do auto-review usage limit, đã kiểm tra lại sau thời điểm reset được công cụ chỉ định và được phép; không bypass quyền.

### Lịch sử — sửa PowerShell CPU hang, chỉ chẩn đoán

- Yêu cầu hiện tại chỉ debug PowerShell; **không chạy complete_revocation/deployment/rebuild/migration/commit snapshot**. Không dùng quyền triển khai ở checkpoint trước để mở rộng nhiệm vụ mới.
- Root cause đã tái hiện trên PowerShell5.1/Docker thật: `Get-Content` gắn PSDrive/PSProvider/path metadata vào các string ở `original_stage_exit_codes`; final ConvertTo-Json -Depth20 duyệt graph đó và kẹt CPU. Canonical từng trường thực tế chạy nhanh. Timeout15s xác định serialize-report, timeout10s xác định chính xác serialize-field-original_stage_exit_codes. Đổi sang File.ReadAllLines chuỗi CLR, giữ regex lọc an toàn.
- Standalone inspector cuối **PASS thật, 4344ms, exit0**, `.cache/rollback-diagnostic-20261118T042213Z-5de8fc9c.json`. Docker read-only inspect/config được phép qua sandbox escalation trong lượt này; không gọi deploy hoặc đổi ACL. App vẫn Running, PostgreSQL Healthy; health localhost/LAN200, OpenAPI chưa revoke/restore.
- **Rollback chưa PASS:** tag/source label/Env khớp nhưng User container chuỗi rỗng/image null; report legacy_startup_verification_passed=false và rollback_verified=false. Không normalize bỏ mismatch hoặc tạo probe/snapshot mới trong nhiệm vụ debug; chỉ xác minh effective config theo helper/ID guard trong bước được phép tiếp theo.
- Thêm windows_job.py/run_rollback_diagnostic.py: worker suspended gắn Windows Job rồi resume, deadline giết/xác minh đúng process tree, không kill theo tên hoặc chạm Docker daemon. Inspector lưu stage/timings trước từng bước; supervisor ghi FAILED khi timeout. complete_revocation gọi worker riêng, preflight có deadline, lưu FAILED/failed_stage ngay khi bắt exception, không rollback/rebuild khi diagnostic chưa đạt.
- Canonical thêm copy CLR string/giới hạn depth32/nodes4096/time2s và reject object không phải JSON; vẫn giữ null/empty, array order và guard khởi động/Env. Invoke-RollbackDocker ghi start/elapsed/exit-code, không raw inspect/ENV.
- Tests cuối **29 PASS/0 FAIL/ERROR/SKIP**, Windows PowerShell5.1 thật:20 Docker-mock guard tests +9 runtime/process tests thật; `.cache/powershell-stuck-final.xml`. Parse4 PS scripts/py_compile PASS. Không chạy full pytest, PostgreSQL migration hoặc test OCR thật trong nhiệm vụ này. Full107/PG17 baseline91 bên dưới là lịch sử, không cộng suy ra suite mới đã PASS.
- **Backup đã cũ:** pre-check chỉ đọc `.cache/deployment-check-before-1d1c223876e142a685568f71dd0c0c64.json` FAIL do live17 records/18 files so với backup16/17. Kiểm đối chiếu riêng `.cache/diagnostic-data-preservation-20261118.json` xác nhận16 bản ghi/17 file cũ nguyên fingerprint/hash, thêm1 record/file mới; không sửa hoặc đọc/in dữ liệu nhân sự để thử nghiệm. Giữ backup cũ, lần deploy sau cần backup mới/restore17/migration test riêng trước rollout.
- File sửa: rollback_image.ps1, inspect_rollback.ps1, complete_revocation.ps1, test_rollback_image.py; mới windows_job.py/run_rollback_diagnostic.py/test_diagnostic_runtime.py và [POWERSHELL_DIAGNOSTICS.md](POWERSHELL_DIAGNOSTICS.md). Handoff/CHANGELOG/REVOCATION/DEPLOYMENT_VERIFICATION cập nhật theo bằng chứng mới. Không thay business app, Compose, Dockerfile, DB/volumes/ảnh.
- Resume bằng **lệnh chẩn đoán riêng**, không lệnh deployment: `powershell.exe -NoProfile -NonInteractive -File .\scripts\inspect_rollback.ps1 -RolloutDirectory .cache\rollout-20261118-094132-ce4f53d2 -TimeoutSeconds 30`. Tiêu chí PASS hai lớp ở POWERSHELL_DIAGNOSTICS.md. PID33652 không còn quan sát được khi kiểm tra đầu lượt; không tự kill PID cũ. Report IN_PROGRESS của lần cũ giữ nguyên lịch sử, không coi còn chạy chỉ từ file.

### Lịch sử — checkpoint chuẩn bị triển khai 2026-11-18

- Yêu cầu mới cho phép triển khai app sau guard và kiểm thử bằng đúng một bản ghi giả lập riêng. Không viết lại nghiệp vụ, không sửa hồ sơ thật, reset DB/volume hoặc xóa ảnh. Prototype LAN chưa auth/HTTPS, không dùng Internet.
- Docker CLI/pipe vẫn không truy cập được từ sandbox. Đã tạo `scripts/complete_revocation.ps1`: diagnostic rollback hiện có; kiểm độ mới backup, tạo/restore/migrate PostgreSQL17 riêng nếu cần; gọi deploy app riêng; nghiệm thu API và Edge thật qua IP LAN; kiểm lại fingerprint/ảnh/Excel/runtime; chỉ ghi SUCCESS sau tất cả bước đạt. Nếu thất bại chỉ rollback app khi image đã xác minh và dữ liệu chưa có lifecycle events; không restore/downgrade database tự động.
- Đã thấy `.cache/deployment-result-20261118-105320-a5cc200e.json` do lần chạy ngoài sandbox tạo, còn **IN_PROGRESS/initialize**, chưa có kết quả cuối hoặc sanitized diagnostic. Báo cáo của phiên bản script lúc bắt đầu chưa lưu từng stage; không suy ra đang treo tại initialize. Bản script hiện tại đã lưu stage/timestamp cho lần chạy tiếp theo. Không chạy hai rollout đồng thời.
- Kiểm lại HTTP localhost và LAN trên chính máy chủ: health200, DB ok/OCR ready; OpenAPI vẫn chưa có revoke/restore. **Chưa đạt acceptance; chưa xác định được predicate Docker thật gây lỗi dòng118 cũ.** Chờ báo cáo/terminal của operator, không tự mở ACL hoặc lách quyền Docker.
- Rollback helper hiện so JSON theo cấu trúc (thứ tự object keys không mang ý nghĩa; giữ nguyên array order, kiểu, null/empty). Nếu image metadata khác runtime, daemon phải tạo probe container không chạy, network none/read-only, chứng minh link commit-ID/tag/label và cấu hình hiệu lực/Env khớp. Không tự coi null/empty tương đương hoặc bỏ kiểm tra. Đây là hardening có test, **chưa phải root cause đã được chứng minh trên Docker thật**.
- `scripts/accept_deployment.py` kiểm upload/OCR/lưu/thu hồi/khôi phục/XLSX trên bản ghi giả lập mới; `check_lan_frontend.cjs` chỉ cho phép ghi vào đúng UUID đó và kiểm modal/lý do/filter/read-only/restore trên Edge thật. Kết thúc giữ bản ghi/ảnh giả lập ở trạng thái đã thu hồi. Nếu đạt, tổng sẽ thêm1 bản ghi/ảnh; tiêu chí là bảo toàn16 bản ghi và17 file cũ, không phải giữ tổng không đổi. Chưa chạy nghiệm thu thật được xác nhận.
- `check_deployment.py` hỗ trợ loại đúng UUID giả lập khi đối chiếu fingerprint cũ; `can_rollback_app.py` chặn image cũ khi đã có thu hồi/audit; `record_deployment.py` chỉ cập nhật tài liệu từ report SUCCESS đầy đủ. Không ghi credentials/OCR nhân sự vào tài liệu.
- Validation lượt này: **18/18 rollback regression PASS** trên Windows PowerShell5.1 với Docker mock (`.cache/rollback-effective-tests.xml`), Python compile/Node syntax/PowerShell parse đạt. Không báo full109 PASS: full suite gần nhất vẫn107 PASS trên PostgreSQL18.6 riêng; PostgreSQL17.12 restore/migration+91 PASS là bằng chứng baseline riêng bên dưới.
- Pre-check đọc thật gần nhất `.cache/deployment-check-before-206b9422e6694cac901f04e7a464ed03.json`: PostgreSQL17.12,16 bản ghi/17 file cũ khớp backup. Chuỗi operator bắt buộc kiểm lại trước deploy, tạo backup mới nếu lệch. Backup hiện có không bị xóa.
- Resume: đọc report `deployment-result-*` mới nhất và `rollback-diagnostic-*.json` đã loại secrets trước; nếu IN_PROGRESS hỏi trạng thái terminal, không khởi động rollout thứ hai. Lệnh duy nhất khi lần trước đã kết thúc: `powershell -NoProfile -File .\scripts\complete_revocation.ps1 -Backup .cache\deployment-backup-20261118T020510Z-bdd9d1cd`. SUCCESS chỉ hợp lệ khi runtime mới, DB Healthy, API+UI giả lập và fingerprint cũ đều đạt; LAN browser máy chủ không chứng minh máy/VLAN khác.

### Deployment SUCCESS — 2026-11-18 14:31 +0700

- Bằng chứng operator: `.cache/deployment-result-20261118-143052-39a55b58.json`. App container `577377e45827`, image `sha256:443d5f588bf62dc12a1d6f95118fe49edaa125e637d3f8f82f6d0600d8762062`; PostgreSQL Healthy, container/volume DB giữ nguyên.
- Backup đã kiểm chứng; 17 bản ghi và 18 file cũ được đối chiếu bảo toàn. Không sửa hồ sơ nhân sự để thử nghiệm.
- OpenAPI revoke/restore, API thật và giao diện LAN trên browser máy chủ đã PASS; hộp thoại/lý do bắt buộc, thu hồi/khôi phục dữ liệu giả lập, Excel7 cột/loại revoked, ảnh/OCR giữ nguyên; không có runtime ERROR/CRITICAL/Traceback trong cửa sổ rollout. Chưa coi đây là kiểm thử từ máy khác/VLAN khác.
- Giữ thêm đúng1 bản ghi/ảnh giả lập để kiểm toán, kết thúc ở trạng thái đã thu hồi. Không xóa vật lý DB/volume/ảnh; prototype chưa có auth/HTTPS, không Internet.
- Rollback image ID `sha256:0c895599b5170edbbe580790c7b6d5cc9aa6240ff6ba6a573e236af105020459`. Không dùng image cũ không biết lọc revoked sau khi đã có audit thu hồi; không downgrade/xóa schema.

## 1. Đọc nhanh khi tiếp tục

- Đọc [AGENTS.md](../AGENTS.md), tài liệu này và [CHANGELOG.md](CHANGELOG.md); chỉ tải skill phù hợp.
- Chốt phạm vi yêu cầu mới, kiểm tra lại trạng thái thực tế trước khi dùng thông tin cũ. Không tự thực hiện mọi backlog hoặc thay database.
- Git hiện **chưa được khởi tạo/không nhận diện repository** tại workspace: `git status --short` và `git rev-parse --show-toplevel` đều báo `fatal: not a git repository`. Không có branch/commit/diff Git để xác nhận; phiên này không chạy git init.
- Bốn skill chuyên biệt **hiện đã có** trong `.agents/skills/`, khớp SHA-256 bản đóng gói. Thông tin “chưa cài” ở báo cáo cũ là lịch sử; xem mục 6.
- **Mới nhất:** deployment SUCCESS, bằng chứng `.cache/deployment-result-20261118-143052-39a55b58.json`; xem checkpoint nghiệm thu ngay đầu tài liệu. Các checkpoint chờ Docker bên dưới là lịch sử.
- Kết quả lịch sử giai đoạn Điều 1/SĐT: **67 pytest PASS, 0 FAIL, 0 ERROR, 0 SKIP**, 10 bài tích hợp PostgreSQL/OCR; **Edge 17/17 và Chrome 17/17 PASS**. Đã chạy ảnh thật `Data/anh.jpg` bằng vie+eng: 6/6 field đối chiếu CORRECT, lưu/đọc ảnh gốc, duplicate và XLSX/openpyxl PASS. Không chạy lại ảnh nhân sự thật trong nhiệm vụ thu hồi; không coi đây là kết quả tích hợp Docker/PostgreSQL 17.
- Đã nâng cấp tách Điều 1, nhãn/định dạng/confidence SĐT, null ở parser/API và loại Email khỏi dữ liệu OCR nghiệp vụ. Giữ schema PostgreSQL/legacy NOT NULL bằng adapter, ngày DATE, ảnh ngoài DB; không sửa dữ liệu production hoặc xóa database. Xem checkpoint mới dưới đây trước các mục lịch sử.

### Checkpoint mới nhất — debug commit verification, chưa kết luận root cause (2026-11-18)

- Yêu cầu hiện tại: tìm chính xác nguyên nhân verification, không sửa theo phỏng đoán; giữ rollback/backup, không sửa dữ liệu production. Deployment mới chỉ được tiếp tục sau khi rollback thật được xác minh; **chưa deploy thành công**.
- Đã đọc lại AGENTS/handoff/REVOCATION và toàn bộ rollback_image.ps1/deploy_revocation.ps1. Lần lỗi thật ở **.cache/rollout-20261118-094132-ce4f53d2/**. Sandbox PermissionError khi đọc thư mục có ACL; Docker CLI không có quyền, không đổi ACL/không bypass. Không đọc được log/private metadata thật trong lượt này.
- Điều kiện gộp dòng118 cũ gồm image không inspect được, Id khác commit stdout, label nguồn khác app container ID hoặc startup/Env khác. Không đủ dữ liệu để chọn một nhánh. Đặc biệt commit stdout ID cũ không được log nên có thể cần snapshot chẩn đoán độc lập nếu các kiểm tra khác đều khớp. Không coi JSON khác biểu diễn là root cause khi chưa có dữ liệu thật.
- Thêm **scripts/inspect_rollback.ps1**: mặc định chỉ Docker inspect/context/version/info và đọc stage exit-code của rollout; xuất .cache/rollback-diagnostic-TIMESTAMP-UUID.json chứa ID/reference/tag, bool từng thuộc tính, kiểu/count/key của startup metadata, Env equality/count nhưng **không Env/Cmd values hoặc credentials**. Không commit/rebuild khi không có switch. Operator đã được yêu cầu chạy ngoài sandbox, **chưa nhận report thực tế**. `-CreateSnapshot` là tùy chọn explicit, tạo snapshot app local độc lập/có pause mặc định, không deploy; không tự dùng trong lượt này.
- Thêm Get-RollbackCommitVerification trong helper và ghi **rollback-verification.private.json** trước throw: inspect/id/label/startup/Env predicates, trường startup khác và ID/tag đã xác thực, không raw Config/Env. Giữ nguyên ý nghĩa kiểm tra và gate trước rebuild, không normalize/bỏ qua mismatch để ép PASS. deploy_revocation.ps1 được audit, không thay trong lượt này.
- Tests: baseline full103 PASS; thêm2 diagnostic redaction/read-only và2 failure label/commit-ID thành **16 tests rollback**. Một lượt thêm test lỗi harness JSON calls (12PASS/2FAIL), đã sửa serializer test, không bỏ assertion. Lượt cuối **107 PASS/0 FAIL/0 ERROR/0 SKIP** trên PostgreSQL18.6 riêng, port63345/server đã dừng/data giữ, artifact **.cache/system-verification-7bfe1b2ee39949a991a682e201f55270/**. Baseline artifact .cache/system-verification-49e2064d43324b408da25b1a9af6fb5b/. Docker trong PowerShell tests là mock; không gọi đây là verification Docker thật. PostgreSQL17.12 baseline91 PASS là lịch sử đã xác minh.
- Không thay app/schema/Compose/DB production/credentials/volumes/ảnh;17 file storage vẫn khớp backup. Chưa chạy browser trên app mới do chưa rollout. File hiện sửa: rollback_image.ps1, mới inspect_rollback.ps1, test_rollback_image.py và tài liệu handoff/CHANGELOG/REVOCATION/DEPLOYMENT_VERIFICATION/SYSTEM_VERIFICATION.
- **Bước bắt buộc tiếp theo ngoài sandbox:** `scripts/inspect_rollback.ps1 -RolloutDirectory .cache/rollout-20261118-094132-ce4f53d2`; đọc sanitized report từ .cache, xác định chính xác predicate/shape/IDs thật trước sửa. Nếu thiếu commit stdout ID, cân nhắc explicit -CreateSnapshot trong cửa sổ phù hợp, không rebuild. Chỉ khi verification thật PASS mới chạy lại deploy_revocation.ps1 với backup đã xác minh. Không báo fix root cause hoặc deployment SUCCESS lúc chưa có bằng chứng.

### Lịch sử — sửa guard rollback image (2026-11-18)

- Người dùng báo `docker image tag` recorded container Image ID trả No such image, script dừng Cannot retain rollback image. Chưa rebuild, giữ app/DB/volumes. Yêu cầu mới **chỉ sửa và test script, không chạy production deployment**; không tiếp tục yêu cầu operator rollout của checkpoint trước trong nhiệm vụ này.
- Nguyên nhân trực tiếp: script cũ coi container.Image là bằng chứng image còn tag được trong store; container runtime đang chạy không bảo đảm lookup đó còn hợp lệ. Config.Image là reference có thể đã retag; phải inspect image và đối chiếu Id. Chưa kiểm chứng được nguyên nhân sâu là image removal/store/context/digest; không đổi store hay prune.
- Thêm scripts/rollback_image.ps1: typed container/image inspect, ưu tiên tag ID/reference có Id và startup config khớp, verify tag; fallback docker commit từ đúng running container (recheck, giữ pause mặc định), kiểm returned imageID/tag/label nguồn/startup/Env. Sai bất kỳ bước nào dừng trước rebuild. Không export/import/push/remove/DB changes.
- Sửa deploy_revocation.ps1: dot-source helper, rollout folder/tag có UUID chống trùng; ACL metadata current user/SYSTEM/Administrators; lưu rollback-image.private.json và before.json có imageID thực/method, không Env/raw inspect; kiểm Compose app container chưa đổi rồi mới compose up. Image commit có thể chứa secrets; chỉ local, quyền đọc theo Docker daemon; mounted DB/storage không nằm trong image.
- Thêm tests/test_rollback_image.py: **12/12 PASS thực PowerShell5.1.26100.9818 với mock Docker**, chạy đoạn gate/metadata/build từ deploy script thật. TagID/reference, missing/moved image, tag fail/verification mismatch, commit fail/uninspectable/wrong command/wrong Env, stopped source/tag conflict. Nhánh lỗi không gọi compose up/ghi before.json, không leak sentinel Env. Không dùng Docker daemon thật trong tests.
- Chạy full scripts/verify_system.py với PYTEST_ADDOPTS='-o cache_dir=.cache/pytest-rollback-cache': **103 PASS/0 FAIL/0 ERROR/0 SKIP** trên cluster PostgreSQL18.6 riêng, port59207, đã dừng/không xóa data; artifact **.cache/system-verification-2eb0353a23694d30be894e9b392d47d7/**. Standalone12 test đầu có warning cache .pytest_cache Access denied; dùng cache_dir riêng cho lượt full, không đổi ACL cache cũ. Không gọi103 là suite PG17/real Docker commit.
- Syntax helper/deploy PS5 PASS, ACL test trên thư mục mới có3 explicit rules và inheritance protected. App live health200;17 storage files hash khớp backup. Không sửa production DB/ảnh/.env/Compose/Dockerfile hoặc app source; không chạy lại browser/LAN feature test vì chưa rollout.
- Pre-check chỉ đọc cuối nhiệm vụ **PASS** tại .cache/deployment-check-before-65e06672d2464c00b62ef8349b04a906.json: backup17 hợp lệ,16 giá trị bản ghi cũ/fingerprint và17 file giữ nguyên, production_record_writes=false. Validation UTF-8/code fences/liên kết file nội bộ của5 tài liệu đạt.
- File nhiệm vụ sửa: deploy_revocation.ps1, mới rollback_image.ps1/test_rollback_image.py; cập nhật handoff/CHANGELOG/REVOCATION/DEPLOYMENT_VERIFICATION/SYSTEM_VERIFICATION. Lệnh operator khi được tiếp tục deploy: `scripts/deploy_revocation.ps1 -Backup .cache/deployment-backup-20261118T020510Z-bdd9d1cd`. Giữ guard, nếu commit cũng lỗi thì dừng; chưa xác minh commit thực tế trong sandbox bị chặn Docker.

### Lịch sử — PostgreSQL17 PASS / chờ rollout (2026-11-18)

- Người dùng đã chạy verify_postgres17_backup.py ngoài sandbox. Agent đọc actual manifest + summary + JUnit tại **.cache/system-verification-7b2589e3d9024a92a69940838bdaae7d/**: đúng image PostgreSQL17.12, restore/migration/idempotence PASS, **91/91 pytest**, 16 ảnh đối chiếu, test container dừng và volume giữ, production_writes=false.
- Backup **.cache/deployment-backup-20261118T020510Z-bdd9d1cd/** hiện backup_complete=true/restore_postgresql17.passed=true. Lỗi restore18.6 pg_attver là lịch sử, không bị xóa khỏi manifest. Hash dump/storage và fingerprint live16 bản ghi vẫn khớp, pre-check thật PASS ở .cache/deployment-check-before-87a1208000c64002bddfd4c03502142b.json.
- Thêm scripts/check_deployment.py (before/after chỉ đọc), scripts/deploy_revocation.ps1 (operator rollout riêng app, giữ tag rollback, kiểm mounts/DB container-volume không đổi), scripts/check_lan_frontend.cjs (browser host qua LAN URL, chặn mọi request ghi/không screenshot nhân sự). Syntax Python/PowerShell/Node đạt; Docker phần rollout chưa chạy được trong sandbox.
- Đã yêu cầu operator chạy deploy_revocation.ps1 ngoài Codex; chờ kết quả và sau đó agent tự kiểm API/XLSX/fingerprint/ảnh và browser LAN. Không ghi live migration/API mới hoặc rollout hoàn thành trước kết quả thật. Không thêm bản ghi thử hoặc thu hồi hồ sơ thật trên live.

### Lịch sử — pre-deploy dừng an toàn (2026-11-18)

- Đã đọc AGENTS/handoff/REVOCATION/SYSTEM_VERIFICATION/Compose/schema_migrations và hai skill PostgreSQL/QA. Audit migration source chỉ cộng nullable columns/bảng audit/version, chưa áp dụng trên production.
- Docker CLI không có PATH, đường dẫn per-user Access denied; probe hai named pipe dockerDesktopLinuxEngine/docker_engine PermissionError. Không nới quyền, không dùng GUI terminal để vượt chặn, không thay firewall. Health localhost:8001 HTTP 200; chưa inspect Engine/container IDs/Health hoặc rebuild.
- SQL production **chỉ đọc** qua localhost:5433 xác nhận version thực **PostgreSQL 17.12 (Debian 17.12-1.pgdg13+1)**, server port 5432, public chỉ có documents với **16 bản ghi**, chưa revoked_at. Dùng cấu hình bí mật trong bộ nhớ, không in credentials hoặc dữ liệu nhân sự.
- Tạo backup host tại **.cache/deployment-backup-20261118T020510Z-bdd9d1cd/**: database.dump 13.878 byte bằng pg_dump18.6/shared snapshot READ ONLY; storage 17 file gồm placeholder, 11.224.457 byte. SHA dump/copy/source khớp; 16 ảnh tham chiếu khớp host/backup/ảnh API đang phục vụ. Fingerprint toàn bộ giá trị cột cũ trước/sau không đổi.
- **Restore FAIL:** archive có ALTER COLUMN SET pg_attver, native PostgreSQL18.6 riêng không nhận; single-transaction rollback, server restore riêng đã dừng (pg_ctl status exit3), giữ cluster/data. Không strip option, không coi TOC/hash là restore PASS. manifest artifacts_complete=true nhưng backup_complete=false/restore_postgresql17=false. Không rebuild/recreate app, không migrate/update production hoặc thu hồi thử bản ghi thật.
- Thêm scripts/backup_deployment.py và scripts/verify_postgres17_backup.py; script PG17 lấy đúng image DB, tạo container/volume mới/localhost port riêng, restore/migrate bản sao, pytest trên DB rỗng khác, rồi stop test container/giữ volume. **Chưa chạy Docker17**; preflight CLI dừng đúng khi thiếu quyền. Đã hỏi người dùng chạy script PG17 ngoài Codex, chưa có kết quả xác minh.
- Thêm .dockerignore loại backups/credentials/ảnh/dev cache khỏi build context. Không sửa app/Compose/Dockerfile hoặc requirements. Test harness nhận OCR_TEST_SERVER_PORT để phân biệt mapped host port với container 5432; native verify_system đặt port rõ ràng. Regression đã chạy lại: **91 PASS/0 FAIL/0 ERROR/0 SKIP** trên PostgreSQL18.6 riêng, port59963/server đã dừng, artifact **.cache/system-verification-352aa0d28fe848d9a8bd45c6653a6970/**. Scripts py_compile đạt; không gọi đây là test PG17/rollout. Browser/LAN mới chưa chạy vì dừng trước deploy.
- Tài liệu [DEPLOYMENT_VERIFICATION.md](DEPLOYMENT_VERIFICATION.md) ghi PASS/FAIL/BLOCKED, backup/rollback và bước tiếp. Không cần rollback live vì chưa thay deployment. Cần restore/migration17 PASS, backup đủ mới, CLI inspect đúng mounts/imageID/project, rồi mới rebuild riêng app. Không dùng image cũ không lọc revoked sau khi đã có thu hồi.

### Lịch sử — Thu hồi/khôi phục source (2026-11-18)

- **Phạm vi người dùng cập nhật:** prototype trên LAN công ty, chưa cần đăng nhập/phân quyền, không Internet. Không xác minh hoặc tự ghi danh tính người thao tác. Phạm vi này cập nhật chỉ dẫn localhost của checkpoint mạng ngày 17; không tự thay firewall hoặc suy ra /22 được IT duyệt.
- Đã đọc AGENTS/handoff, source thực và ba skill modern-web-guidance, postgresql-data-engineer, ocr-qa-engineer. CLI modern-web-guidance offline thiếu cache, online EACCES; tra cứu nguồn chính thức/MDN dialog làm fallback, không tuyên bố retrieve thành công. Các skill không thay đổi.
- **Backend/model:** thêm revoked_at TIMESTAMPTZ, revoked_reason TEXT, revoked_by nullable; actor luôn NULL. Thêm document_lifecycle_events có FK RESTRICT, action/reason/timestamp/actor NULL, index tra cứu theo document/time. Revoke/restore và PATCH dùng khóa dòng; trạng thái và event commit cùng transaction. Thu hồi lặp/khôi phục lặp/PATCH revoked trả 409; không xóa file, record, JSONB hay thay SHA/OCR status.
- **API:** POST /api/documents/{id}/revoke bắt buộc reason trim, tối đa 2000; POST restore nhận {}; list state active/revoked/all mặc định active, total/active_count khớp tìm kiếm. Detail/PATCH/lifecycle trả 100 audit event mới nhất; bảng giữ đầy đủ lịch sử. Client không được gửi revoked_by/actor_id. Origin/Fetch Metadata/X-OCR-Action chặn request khác nguồn/thiếu xác nhận (403), **không phải phân quyền**. Không có bài test auth/RBAC PASS vì chưa triển khai theo yêu cầu mới.
- **UI/Excel:** nút trên dòng/chi tiết, native modal xác nhận, lý do bắt buộc, Hủy/Escape, thông báo lỗi/thành công, bộ lọc/nhãn hiệu lực, đọc ảnh và audit. Read-only khi revoked; restore có xác nhận. Copy kiểm lại server, XLSX luôn lọc active; vẫn 7 cột/phone text/ngày dd/mm/yyyy, không Email. Upload trùng ảnh revoked không tự khôi phục. Xử lý stale state khi client khác thu hồi và request 409.
- **Migration:** app/schema_migrations.py version 1, chạy tự động khi startup app mới, một transaction với create_all bảng thiếu; advisory lock, lock_timeout 5s; ALTER ADD các cột nullable, tạo bảng audit/version. Không Alembic, không DROP/TRUNCATE/backfill dữ liệu cũ hoặc downgrade phá hủy. Đã test legacy có dữ liệu, gọi lại idempotent và rollback toàn DDL khi tiêm lỗi sau ALTER. Chưa chạy trên database người dùng.
- **Kiểm thử:** baseline source cũ xác minh lại 67/67 PASS. Sau sửa lượt đầu 89/89, lượt cuối **91/91 PASS**: 57 unit/CLI và 34 PostgreSQL/API/OCR/storage/migration integration. 24 ca integration mới (tính parameterized) gồm validation, 403/404/409, audit/rollback revoke và restore, commit rồi refresh lỗi, concurrent revoke, default list/count/export, duplicate revoked, bảo toàn nguồn và migration. PostgreSQL 18.6, Python 3.12.14, pip check đạt. Test server riêng cổng 55303 đã dừng, không xóa dữ liệu test. Không coi là test Docker/PostgreSQL 17.
- Artifact private: baseline .cache/system-verification-50a8dc9fbc4e4785b8e474ab645b90af/; lượt đầu .cache/system-verification-991ce8b9846841eea7cce60aaedc01c9/; lượt cuối .cache/system-verification-7e70219eb5724a5eb13919e67eb0ecbd/ (summary.json, pytest.xml, logs). `production_access=false`, `database_deleted=false`, `private_server_stopped=true` ở cả ba summary. Không đưa artifacts lên Git.
- **Browser:** Edge 157.0.4341.60 và Chrome 157.0.8103.79 mỗi lượt cuối **26 PASS, 0 FAIL/SKIP**, chạy tuần tự, API mock. Một lượt trung gian 19/23 do assertion clipboard đọc trước request xác minh mới hoàn tất; đã chờ điều kiện thực và phục hồi focus sau nút pending bị disable, 23/23 rồi thêm 3 ca stale/pending/conflict thành 26/26. Node ban đầu không tìm playwright; dùng NODE_PATH bundled trong mục 5, không cài dependency runtime mới.
- **Docker đang chạy:** GET localhost:8001 health HTTP 200, DB ok/OCR ready. GET OpenAPI xác nhận chưa có endpoint /revoke. Docker Desktop/backend đang chạy, CLI không nhận diện và thư mục per-user bị Access denied; chưa compose config/inspect/build/recreate. Dockerfile COPY app/static đã bao gồm source mới khi build; Compose/DB ports/volumes giữ nguyên. Hướng dẫn operator backup rồi `docker compose up -d --build --no-deps app` ở [REVOCATION.md](REVOCATION.md).
- **Bảo toàn:** không sửa .env, credentials, database production, volumes, ảnh gốc, firewall hoặc power settings. Không chạy ảnh Data/anh.jpg; tests dùng dữ liệu giả lập/cluster riêng. Không sửa OCR/parser, Excel generator, Dockerfile/Compose hoặc requirements. Đã tạo baseline hash storage/Docker config riêng trong .cache/revocation-originals-baseline.json để đối chiếu sau cập nhật.
- **Validation cuối:** UTF-8/code fences/liên kết file nội bộ của 5 tài liệu cập nhật đạt; node --check và compileall app đạt. Hash storage/images cùng Dockerfile/Compose trước/sau không đổi; ba summary 67/89/91 đều 0 FAIL/ERROR/SKIP và server test đã dừng. Không thêm dependency runtime hoặc đổi đường dẫn lưu ảnh.
- **File:** app/db.py, app/main.py, app/schema_migrations.py (mới); static/index.html, app.js, style.css; tests/test_system_integration.py, frontend.test.cjs; README.md, CHANGELOG.md, SYSTEM_VERIFICATION.md, handoff này và REVOCATION.md (mới). Tổng 13 file source/tests/docs.
- **Giới hạn/tiếp theo:** hoàn tất rollout qua terminal có Docker CLI sau backup và xác nhận project/volume, kiểm migration trên bản sao PostgreSQL 17, kiểm smoke prototype bằng dữ liệu giả lập. Chưa có user/RBAC/HTTPS/audit có danh tính; mọi người truy cập app đều có thể thu hồi/khôi phục. Không triển khai Internet. Không rollback sang image cũ không biết lọc revoked sau khi đã có thu hồi; không xóa cột audit để rollback.

### Lịch sử — Docker Desktop và truy cập nội bộ (2026-11-17)

Chi tiết kết quả, lệnh đọc trạng thái và phương án IT triển khai ở [LAN_DEPLOYMENT.md](LAN_DEPLOYMENT.md). Đã đọc AGENTS/README/handoff/Compose/Dockerfile, source API/DB và skill postgresql-data-engineer. Chỉ sửa tài liệu; không đổi ứng dụng, Compose, firewall, volumes/database/ảnh hoặc cấu hình nguồn.

- **IP LAN vật lý:** Wi-Fi Intel AX211, `192.168.2.188/22`, gateway `192.168.1.1`; subnet tính được `192.168.0.0/22` chưa được IT duyệt. Ethernet ngắt, WSL `172.25.0.1` không phải IP truy cập người dùng.
- **Đã kiểm chứng trực tiếp:** GET `/` và `/api/health` tại `127.0.0.1:8001` và `192.168.2.188:8001` đều HTTP 200; health trả database postgresql:ok, ocr ready, version 0.2.0. LAN self-access đã thực hiện trước khi người dùng yêu cầu chỉ tiếp tục localhost. Netstat xác nhận Docker backend giữ `0.0.0.0:8001`, DB chỉ `127.0.0.1:5433`; TCP localhost DB mở, TCP LAN IP:5433 từ chối.
- **Máy khác:** người dùng trả lời “Đã ok” cho yêu cầu thử health từ máy khác. Ghi nhận là xác nhận của người dùng; chưa có VLAN/response chi tiết, chưa xác minh nhiều VLAN hoặc toàn công ty.
- **Docker:** Desktop/backend đang chạy; app Running và PostgreSQL 17 Healthy do người dùng cung cấp. CLI không có trong PATH và đường dẫn per-user không gọi được trong phiên agent, một số đường dẫn bị Access denied; UI chưa xác minh được runtime. Dockerfile khai báo Uvicorn `0.0.0.0:8000`, chưa đọc command/socket thực tế trong container. Compose khai báo restart unless-stopped, DB named volume pg_data và bind ./storage; chưa inspect mounts/restart policy, recreate/reboot hoặc restore drill.
- **Firewall:** netsh báo cả 3 profile ON, BlockInbound/AllowOutbound. Có hai rule inbound Docker backend Public/Any nguồn/Any cổng cho TCP/UDP. CIM bị Access denied, chưa biết profile/GPO hiệu lực. Không thay rule; thêm Allow hẹp không tự khắc phục Allow rộng.
- **Lưu trữ:** host storage/images tồn tại, 3 file gồm placeholder, 5.607.661 byte; chưa chứng minh durability sau restart. Không đọc/xuất dữ liệu nhân sự hoặc sửa DB để thử. Backup phải đi cùng DB + ảnh gốc và restore riêng, xem runbook.
- **Blocker go-live:** chưa có authentication/authorization/HTTPS; OpenAPI localhost không có security schemes và 0/8 operation có security requirement, source API không có kiểm quyền. Không kiểm mật khẩu thật; fallback demo còn trong source/config, cần IT quản lý secrets. Chưa có CIDR/VLAN chính thức được duyệt.
- **Chỉ dẫn mới của người dùng:** chỉ tiếp tục localhost bằng dữ liệu giả lập khi chưa có xác thực/HTTPS; không mặc định /22 được phép, không tự sửa firewall. Mapping hiện vẫn `0.0.0.0:8001:8000`, **chưa cô lập localhost**. Đề xuất IT thu hẹp về `127.0.0.1:8001:8000` và recreate app trong cửa sổ bảo trì; chưa áp dụng hoặc mở thêm mạng.
- **Power/startup:** AC sleep timer Never, DC 180 giây; chưa kiểm lid/critical battery, Docker Desktop autostart hoặc boot trước đăng nhập. Restart policy trong file không đảm bảo Docker daemon tự khởi động. Không reboot hoặc thay power plan.
- **File giai đoạn này:** sửa README.md, SESSION_HANDOFF.md, CHANGELOG.md; tạo LAN_DEPLOYMENT.md. `start_windows.bat` vẫn mở nhầm localhost:8000 dù Compose dùng 8001; đã ghi workaround mở URL 8001 thủ công, chưa sửa script.
- **Validation tài liệu:** cả 4 file đọc UTF-8 tốt, code fences cân bằng, không có liên kết file nội bộ bị thiếu. So SHA-256 15 file app/static/Docker/storage trong snapshot trước/sau cập nhật tài liệu không phát hiện thay đổi; baseline cục bộ ở .cache/lan-review-baseline.json, không đưa lên Git. Health localhost kiểm tra lần cuối vẫn HTTP 200, database ok/OCR ready. Đây không phải pytest hoặc kiểm chứng persistence sau reboot.
- **Việc tiếp theo:** IT duyệt CIDR/VLAN/profile/GPO và xử lý rule rộng; cô lập thử nghiệm; xác minh Docker runtime/mounts bằng terminal có CLI; triển khai SSO/quyền/TLS/DNS và chặn bypass; duyệt startup/power/backup, rồi kiểm từng VLAN bằng dữ liệu giả lập. Không chạy lại kiểm thử LAN trước khi có phạm vi được phép.

## 2. Mục tiêu và kiến trúc hiện tại

Ứng dụng local/nội bộ nhận một ảnh Quyết định điều chuyển, OCR tiếng Việt, **chỉ trích Điều 1**, cho người dùng kiểm tra/chỉnh sửa và copy/xuất Excel đúng 7 cột. Sáu field KIE là họ tên, chức vụ, điện thoại, công trình hiện tại, công trình điều chuyển và ngày điều chuyển; STT do bảng xuất tạo.

Luồng hiện có:

```text
static HTML/CSS/JS → FastAPI upload → validate ảnh → Tesseract → cô lập Điều 1/KIE regex
                                      ├─ nguyên byte ảnh → storage/images/YYYY/MM/
                                      └─ metadata/text/fields/JSONB → PostgreSQL
PostgreSQL → API lịch sử/chỉnh sửa/ảnh theo UUID → clipboard TSV hoặc XLSX
```

| Thành phần | File thực tế và hành vi đã đọc |
|---|---|
| API | [app/main.py](../app/main.py): health, POST/list/detail/image/PATCH documents, export.xlsx; OCR chạy qua threadpool. |
| OCR | [app/ocr.py](../app/ocr.py): Tesseract OEM 1, PSM 3, timeout 50s; giữ pixel ảnh, scale có điều kiện. Word spans/boxes/confidence phục vụ review; hàm ocr_image vẫn trả tuple cũ, ocr_image_details dùng cho API. |
| KIE | [app/parser.py](../app/parser.py): cô lập Điều 1 rồi regex/context; ParseOutput có fields, warnings, status và nội dung nguồn. |
| Ảnh | [app/storage.py](../app/storage.py): kiểm nội dung tệp, 15 MiB/20 triệu pixel, EXIF transpose, RGB; lưu ảnh gốc bằng SHA-256/O_EXCL. |
| DB | [app/db.py](../app/db.py): SQLAlchemy 2.x/psycopg/PostgreSQL; UUID, SHA-256/path UNIQUE, text/fields, JSONB, OCR status, revoked metadata và audit events; startup chạy [migration cộng thêm version 1](../app/schema_migrations.py), chưa có Alembic. |
| Excel | [app/excel.py](../app/excel.py): XLSX bằng stdlib, 7 cột, text giữ số 0 đầu, ngày hiển thị dd/mm/yyyy. |
| Frontend | [static/index.html](../static/index.html), [static/app.js](../static/app.js), [static/style.css](../static/style.css): chọn/kéo thả/Ctrl+V, preview/phóng to, chỉnh sửa, lịch sử và copy TSV. |

Ảnh nằm ngoài DB; PostgreSQL chỉ lưu đường dẫn/metadata. Không dùng SQLite thay thế PostgreSQL. Không suy đoán field thiếu hoặc lấy dữ liệu Điều 2/3 điền Điều 1. raw_text/article1_text dùng đối chiếu, không đưa nội dung vào tài liệu tiến độ.

## 3. Việc đã hoàn thành và bằng chứng

### Frontend — thực hiện ở giai đoạn trước

- Có luồng xác thực ảnh, giữ preview hợp lệ trước đó khi ảnh mới lỗi, xử lý clipboard null/text/contenteditable, chống upload lặp và trạng thái đang xử lý.
- Có modal preview native, thao tác bằng bàn phím, nhãn/live region, hỗ trợ reduced motion/forced colors và layout màn hình hẹp.
- Có hủy/bỏ kết quả tìm kiếm lịch sử cũ, render theo batch, copy TSV/fallback báo đúng thất bại.
- Các file static hiện khác bản snapshot `.cache/frontend-before/` đã lưu ở phiên trước. Đây là bằng chứng cục bộ, **không phải Git diff/commit**.
- [tests/frontend.test.cjs](../tests/frontend.test.cjs) và [package.json](../package.json) có bộ kiểm thử Playwright; chạy lại thành công ở mục 5.

### Skills và giai đoạn thiết lập handoff trước

- Đã tạo 4 skill chuyên biệt ở giai đoạn trước; hiện mỗi bản trong `.agents/skills/` khớp bản gói, và được liệt kê trong danh sách skill của phiên này.
- Báo cáo [VALIDATION.md](../agent-skills-package/VALIDATION.md) giữ kết quả tạo gói trước đó; đã bổ sung trạng thái cài đặt mới, không xóa lịch sử lỗi.
- Giai đoạn thiết lập handoff trước tạo SESSION_HANDOFF.md, CHANGELOG.md và `logs/.gitkeep`; cập nhật AGENTS.md và .gitignore cho workflow tiếp nối/log riêng.
- Riêng giai đoạn thiết lập handoff trước không bật logger, chạy startup app, migration, cài dependency hoặc ghi database. Fingerprint trước/sau giai đoạn đó xác nhận 0 thay đổi: gồm 7 file app, 3 frontend, 4 tests, 215 file skill đã cài, 4 skill đóng gói và các file dependency/khởi động/cấu hình được kiểm tra. Bỏ qua cache bytecode khi so sánh.
- Kiểm tra UTF-8, 31 liên kết nội bộ trong AGENTS/handoff/changelog/VALIDATION và nội dung tài liệu: đạt; logs chỉ có .gitkeep. Rà mẫu connection string/khóa/ảnh nhúng không phát hiện dữ liệu nhạy cảm; đây không phải bảo đảm thay thế review thủ công trước khi commit.

### Giai đoạn kiểm chứng 27 bài trước khi nâng cấp SĐT

- Tạo `.venv` Python 3.12.14; sandbox không tải được PyPI (WinError 10013), sau bước cài ngoài sandbox các dependency đã sẵn sàng và `pip check` đạt.
- Thêm 4 regression thiếu Điều 2: trước sửa 3 FAIL/1 PASS; sau sửa cả 12 bài parser đạt. `isolate_article_1` vẫn cắt trước Điều 3, thêm warning để kết quả REVIEW.
- Khi mở rộng kiểm thử lỗi sau commit, 1/27 bài FAIL: DB đã commit nhưng refresh lỗi làm code xóa ảnh. Đã bỏ xóa ảnh tự động khi DB/response lỗi; giữ ảnh để retry theo SHA-256/đối soát orphan. Test rollback và refresh lỗi đều kiểm chứng retry thành công.
- Thêm [scripts/verify_system.py](../scripts/verify_system.py): initdb cluster riêng trong .cache, mật khẩu test sinh ngẫu nhiên, localhost/cổng riêng, kiểm tra data_directory trước ghi, DB mới, ảnh giả lập, pytest và shutdown; không DROP/TRUNCATE/reset DB.
- Thêm [scripts/codex-project.ps1](../scripts/codex-project.ps1): chỉ định state hiện hữu cho tiến trình con, phục hồi biến môi trường sau khi chạy, không sửa profile/auth người dùng. State chẩn đoán riêng cho phép version/initialize/skills-list thành công.
- Lượt cuối: **27/27 PASS**. Bằng chứng máy đọc nằm trong `.cache/system-verification-70186eef37ba4ff38797e527fe47d1b7/` (summary.json, pytest.xml, logs private); server test cổng 52948 đã dừng.
- Các file quan trọng thay đổi: `app/parser.py`, `app/main.py`, `tests/test_parser.py`, `tests/test_system_integration.py`, `tests/test_codex_environment.py`, `pytest.ini`, hai scripts và tài liệu. `db.py/ocr.py/storage.py/excel.py`, requirements và frontend giữ nguyên hash so với snapshot đã có.
- Báo cáo chi tiết PASS/FAIL và giới hạn: [SYSTEM_VERIFICATION.md](SYSTEM_VERIFICATION.md). Không dùng ảnh ở Data/ hoặc hồ sơ nhân sự thực.

### Lịch sử — nâng cấp Điều 1/SĐT (2026-11-17)

- Đọc lại 4 skill và tài liệu, xác minh baseline **27/27 pytest PASS** trên source trước sửa; không suy từ kết quả phiên trước.
- Bổ sung 34 bài parser/SĐT: 6 nhãn, cùng dòng/dòng sau, định dạng, thiếu/sai chữ số, +84/landline, nhiều số, ngoài Điều 1, footer, Unicode, OCR thiếu dấu, confidence thấp và null. Đợt 32 ca ban đầu có 15 FAIL/17 PASS trước implementation.
- Parser tách trước Điều 2/3, giữ SĐT sau ngày, loại footer khi thiếu ranh giới, không coi dẫn chiếu văn xuôi là tiêu đề. So khớp mốc bằng bản bỏ dấu, giữ giá trị nguồn; không tự điền dấu hoặc chữ số.
- Trường thiếu trả null trong parser/API/JSONB; adapter ghi chuỗi rỗng vào cột text NOT NULL hiện có, Date NULL nếu thiếu. PATCH nhận null và vẫn từ chối field Email. Không cần migration; không sửa db.py hoặc production schema.
- Không có trường Email trong model hiện tại/6-field business schema/UI/Excel; lọc địa chỉ Email khỏi OCR text lưu/hiển thị mới và khỏi response text cũ mà không sửa bản ghi cũ. Ảnh gốc vẫn nguyên byte; raw OCR đầy đủ chỉ nằm ở artifact chẩn đoán riêng.
- PSM 3/4 đọc đúng dấu hơn PSM 6 trên ảnh thật đã đối chiếu. Chọn PSM 3 và không ép contrast/crop; ảnh gốc giữ nguyên. Trên một mẫu, CER NFC+compact khoảng trắng giảm 8/252 → 3/252, WER 8/54 → 3/54, field match 4/6 → 6/6. Không suy rộng thành accuracy toàn hệ thống.
- Thêm openpyxl>=3.1,<4 vào requirements-dev.txt (runtime vẫn xuất bằng stdlib); .venv xác minh openpyxl 3.1.5, pip check đạt. XLSX có Normal style để openpyxl không cảnh báo.
- Kết quả cuối: **67 pytest PASS**, gồm parser 12, SĐT 34, OCR unit 2, Excel/storage 7, CLI 2, integration 10. Browser: Edge/Chrome **17 PASS mỗi browser**, gồm TSV 7 cột/ô rỗng và kéo thả/Ctrl+V.
- Kiểm chứng ảnh thật riêng bằng [scripts/verify_real_image.py](../scripts/verify_real_image.py) dưới runner test: cả 6 field CORRECT, status SUCCESS, OCR 1.760s, confidence trung bình 93.5; DB roundtrip/original bytes/duplicate/DATE và XLSX đọc lại bằng openpyxl PASS. Confidence không phải xác suất đúng.
- Artifact cuối: `.cache/system-verification-3872463ae2be4305993b11132081b18c/`; test server cổng 61695 đã dừng, không DB nào bị xóa. Ghi thêm /Data/ vào .gitignore; không đưa ảnh, tên/số điện thoại hoặc raw OCR vào docs được version control.
- File thay đổi: app/parser.py, app/ocr.py, app/main.py, app/excel.py, requirements-dev.txt, scripts/verify_system.py, scripts/verify_real_image.py, tests/test_parser.py, tests/test_phone_extraction.py, tests/test_ocr.py, tests/test_export_storage.py, tests/test_system_integration.py, tests/frontend.test.cjs, .gitignore và 3 tài liệu handoff/changelog/verification. Frontend runtime HTML/CSS/JS và db.py không đổi.

## 4. Việc chưa hoàn thành, lỗi và giới hạn

| Vấn đề | Bằng chứng/trạng thái | Hướng xử lý khi có nhiệm vụ tương ứng |
|---|---|---|
| Codex CLI home/state | Đã xác minh workaround: state riêng trong .cache chạy version và app-server skills/list, nhận đủ 5 skill, không lỗi. State người dùng hiện hữu trong sandbox vẫn bị Access denied; không sửa Windows profile hoặc auth. | Dùng wrapper với state riêng để chẩn đoán; resume lịch sử cũ ngoài sandbox với state gốc còn cần xác minh. |
| Python project | .venv Python 3.12.14 đã đủ dependencies, pip check đạt; Pillow 12.3.0 đúng requirements. Python 3.15 ở C:/Python315 thiếu stdlib/encodings, không dùng. PyPI vẫn bị chặn trong sandbox. | Dùng .venv; khi thiếu dependency cài từ môi trường được phép, không sửa runtime bundled/sản xuất. |
| Thiếu Điều 2 nhưng còn Điều 3 | Đã sửa: cảnh báo thiếu Điều 2, giữ vùng trước Điều 3 và REVIEW. 4 regression mới cùng 8 bài parser cũ PASS. | Tiếp tục giữ regression; không đổi contract fields ngoài phạm vi. |
| Null/compatibility | Đã xử lý: parser/API/snapshot dùng null; adapter giữ các cột text legacy NOT NULL, PATCH nhận null. API/DB/Excel tests PASS. | Không tự đổi nullability hoặc xóa cột production; model hiện không có Email, chưa inspect schema production. |
| Confidence/boxes OCR | Có word offsets/boxes nội bộ; SĐT có token confidence thấp hơn 60 được REVIEW. Ngưỡng bảo thủ, chưa hiệu chỉnh trên tập lớn; không lưu toàn bộ word data/Email vào JSONB. | Đánh giá đa mẫu, ánh xạ boxes khi scale/rotation và độ chính xác; không coi confidence là accuracy. |
| File/transaction và validation | Đã tái hiện/sửa việc xóa ảnh khi refresh lỗi sau commit. Rollback thật + retry, post-commit refresh lỗi + retry đều PASS. Có thể giữ file orphan khi DB lỗi; chưa có cleanup tự động. Giới hạn PATCH 1500 vs VARCHAR nhỏ hơn vẫn là rủi ro chưa xử lý. | Thiết kế đối soát orphan, test commit acknowledgement/concurrent upload và validation độ dài khi được giao. Không xóa file/bản ghi mù. |
| Tích hợp/migration | Hiện 34 bài tích hợp PASS trên PostgreSQL 18.6/Tesseract 5.4; đã kiểm concurrent revoke, transaction/audit, migration legacy/idempotence/rollback, XLSX và bảo toàn nguồn. Bài ảnh thật PASS là lịch sử; chưa test concurrent upload, Alembic hoặc PostgreSQL 17/Docker cho code mới. | Rollout qua CLI có quyền, kiểm PostgreSQL 17 riêng; failure injection không phải đo accuracy. |
| Git và tính bền vững | Workspace hiện không là repository; chưa có commit/remote/backup được xác nhận. | Quyết định dùng repo đúng hay khởi tạo Git khi được giao; kiểm soát dữ liệu trước khi stage. Tài liệu local không thay thế backup. |

Chưa triển khai authentication/authorization, queue OCR, audit chỉnh sửa OCR hoặc retention. Đã có lịch sử thu hồi/khôi phục nhưng actor chưa xác minh, không phải audit có danh tính/chống giả mạo. Không tự mở rộng sang production hoặc Internet.

## 5. Tests thực tế

Kết quả hiện tại: **91 pytest PASS/0 FAIL/0 ERROR/0 SKIP**, browser **26 PASS mỗi Edge/Chrome**; xem checkpoint thu hồi đầu tài liệu và [SYSTEM_VERIFICATION.md](SYSTEM_VERIFICATION.md). Chạy `.\.venv\Scripts\python.exe scripts/verify_system.py` cho PostgreSQL riêng; không dùng URL production. Các bảng 27 bài bên dưới là lịch sử.

### Lịch sử 27 bài — sau sửa regression và bảo toàn ảnh, trước nâng cấp SĐT

Lệnh: `.\.venv\Scripts\python.exe scripts/verify_system.py`. Runner gọi toàn bộ pytest bằng interpreter project và cấu hình DB/storage test trước khi import ứng dụng.

| Nhóm | PASS | FAIL / ERROR / SKIP |
|---|---:|---|
| Parser: 8 bài cũ + 4 regression | 12 | 0 / 0 / 0 |
| Excel/storage unit | 4 | 0 / 0 / 0 |
| CLI: version và app-server discovery thật, state riêng | 2 | 0 / 0 / 0 |
| FastAPI + PostgreSQL/storage/OCR integration | 9 | 0 / 0 / 0 |
| **Tổng** | **27** | **0 / 0 / 0** |

JUnit ghi 5.841s cho suite cuối (không gồm initdb/shutdown). `pip check` không có dependency lỗi. Integration happy path chạy Tesseract thật và PostgreSQL thật; các failure paths có chủ động gây exception OCR/commit/refresh, không báo chúng như đánh giá accuracy.

Môi trường: pytest 9.2.0, FastAPI 0.163.1, SQLAlchemy 2.0.58, psycopg 3.3.9, Pillow 12.3.0, pytesseract 0.3.13, httpx 0.28.1; PostgreSQL 18.6, Tesseract 5.4.0 có vie+eng.

Không có kết nối xác thực/SQL vào DB production: dịch vụ hiện hữu 5432 chỉ được pg_isready thăm dò, vẫn chạy; mọi write/API test nằm trên cluster test riêng, đã dừng và giữ dữ liệu test. Không có .env được tạo/đổi; storage/images vẫn chỉ có placeholder.

### Lịch sử kiểm thử ở giai đoạn handoff trước

Bảng dưới ghi kết quả trước khi chuẩn bị .venv và sửa lỗi ở giai đoạn kiểm chứng; các dòng “chưa chạy” không còn là trạng thái mới nhất.

| Lệnh/kiểm tra | Kết quả quan sát | Phạm vi và giới hạn |
|---|---|---|
| `node --check static/app.js` | Exit 0 | Cú pháp JS, không phải kiểm thử ứng dụng đầy đủ. |
| `npm.cmd run test:frontend`, BROWSER_CHANNEL=msedge | **16 pass, 0 fail, 0 skip**, Edge 157.0.4341.60 | Browser thật; API đã mock trong test. Gồm Ctrl+V thật, drag/drop mô phỏng, keyboard/preview, lỗi ảnh, upload, TSV, tìm kiếm cũ và layout 320px. |
| Cùng lệnh, BROWSER_CHANNEL=chrome | **16 pass, 0 fail, 0 skip**, Chrome 157.0.8103.79 | Cùng giới hạn mock API; không chứng minh FastAPI/OCR/PostgreSQL. |
| Python bundled `-m pytest -q` | Exit 1: `No module named pytest` | Suite 12 test Python chưa chạy bằng pytest; không báo 12 pass. |
| 8 hàm test trong tests/test_parser.py qua runpy + unittest.FunctionTestCase | **8 pass**, khoảng 0.007s | Chạy assertions parser thật, không phải pytest và không bao gồm 4 test Excel/storage. |
| Ca bổ sung Điều 1 + Điều 3, thiếu Điều 2 | SUCCESS, 0 warning | Reproduction read-only nêu ở mục 4; chưa thêm regression/sửa code. |
| Hash skill | 4/4 bản cài khớp bản gói; modern-web-guidance/SKILL.md khớp hash lịch sử | Không chứng minh standalone CLI đã nạp/thực thi skill thành công. |

Môi trường tái hiện của agent, chỉ dùng nếu các đường dẫn này còn tồn tại:

```powershell
$env:NODE_PATH='C:\Users\Admin\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules'
$env:BROWSER_CHANNEL='msedge' # Đổi thành chrome cho lượt chạy riêng
npm.cmd run test:frontend
```

Python dùng executable `C:\Users\Admin\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe`. Lệnh chạy thay thế cho 8 test parser:

```powershell
& 'C:\Users\Admin\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -c "import runpy,unittest; ns=runpy.run_path('tests/test_parser.py'); suite=unittest.TestSuite(unittest.FunctionTestCase(v,description=k) for k,v in ns.items() if k.startswith('test_')); result=unittest.TextTestRunner().run(suite); raise SystemExit(not result.wasSuccessful())"
```

Các đường dẫn bundled phụ thuộc máy; không cấu hình chúng thành dependency production. NODE_PATH ở lượt chạy này dùng Playwright sẵn có, không xác minh npm install/package lock.

## 6. Agent Skills: lịch sử và hiện tại

| Skill | Bản trong .agents/skills | Bản trong agent-skills-package/skills |
|---|---|---|
| modern-web-guidance | Có, hash không đổi so với báo cáo trước | Không đóng gói lại |
| vietnamese-ocr-engineer | Có, hash khớp bản gói | Có |
| decision-kie-engineer | Có, hash khớp bản gói | Có |
| postgresql-data-engineer | Có, hash khớp bản gói | Có |
| ocr-qa-engineer | Có, hash khớp bản gói; đã đọc khi thu thập kết quả test | Có |

**Lịch sử cần giữ:** lúc tạo gói và lần Copy-Item tiếp theo, cả 4 skill vẫn ở `agent-skills-package/skills/`, chưa cài vào `.agents/skills/` do lỗi quyền ghi/Access denied của sandbox. **Kiểm tra mới:** 4 file đã xuất hiện ở đích và nội dung khớp. Không có Git để xác định ai/thời điểm thực hiện sao chép thành công, không ghi nhận rằng agent handoff đã cài chúng.

Không thiếu skill nào trong nhóm 5. Standalone CLI discovery đã được kiểm chứng bằng initialize + skills/list với state riêng và 2 test CLI PASS; chưa thực hiện eval từng workflow bằng model hoặc resume lịch sử cũ. Các SKILL.md không được sửa trong giai đoạn này.

## 7. Ưu tiên tiếp theo

Đây là backlog đề xuất, không phải quyền tự sửa ngoài yêu cầu mới.

1. **P0 — Trước production:** xử lý xác thực/phân quyền/HTTPS, CIDR IT duyệt và rule Docker Public Any. Yêu cầu mới chấp nhận prototype LAN chưa auth, không Internet; không coi đây là production hoặc tự thay firewall. **P1 — Rollout thu hồi:** backup DB + ảnh, kiểm đúng project/volume, rebuild riêng app qua terminal có CLI; source đã kiểm trên DB riêng nhưng container LAN còn bản cũ. Xem REVOCATION.md.
2. **P1 — Dữ liệu:** thiết kế đối soát file orphan giữ lại khi DB lỗi; bổ sung concurrent duplicate và lỗi mất acknowledgement sau commit; không tự xóa dữ liệu test/production.
3. **P1 — CLI:** kiểm tra resume lịch sử gốc từ terminal người dùng ngoài sandbox; workaround state riêng đã PASS nhưng không mang auth/history cũ sang.
4. **P2 — KIE/API:** contract null đã kiểm chứng; tiếp tục xử lý mismatch độ dài PATCH/VARCHAR và thêm biến thể văn bản khi có mẫu mới.
5. **P2 — Chất lượng OCR:** đã kiểm một ảnh thật và fixture tổng hợp; cần tập có nhãn đa dạng, blur/skew/multi-column, hiệu chỉnh confidence. Raw OCR vẫn sai nhãn SDT và kiểu dash ở mẫu này; không tự sửa ký tự nguồn.
6. **P2 — Hạ tầng:** Git/backup đúng phạm vi; app Docker phản hồi health nhưng suite PostgreSQL 17/Docker Compose và Alembic/migrations chưa kiểm chứng.

## 8. Lệnh khởi động và kiểm thử project

Các lệnh dưới đây là hướng dẫn, **agent chưa thực hiện khởi động/recreate app trỏ DB hiện hữu**. Người dùng hiện đã chạy Docker, agent chỉ kiểm tra GET/health. Startup gọi create_all; xác nhận DATABASE_URL trỏ DB được phép trước khi khởi động. Với Compose hiện bind mọi interface, thực hiện phương án cô lập theo runbook trước khi khởi động/recreate cho thử nghiệm localhost; không tự mở LAN.

### Docker Desktop trên Windows

```powershell
Set-Location D:\OCR_Quyet_Dinh
if (-not (Test-Path -LiteralPath '.env')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}
# Cấu hình .env riêng tư trước lần chạy đầu; không đưa nội dung lên Git/log.
docker compose up -d --build
```

Compose hiện tại: app `http://127.0.0.1:8001`; health `http://127.0.0.1:8001/api/health`. [start_windows.bat](../start_windows.bat) vẫn mở nhầm cổng 8000: mở 8001 thủ công. Không xóa volume database; xem [runbook LAN](LAN_DEPLOYMENT.md) về các blocker và backup trước go-live.

### Python Windows với PostgreSQL đã cấu hình

Cần Python launcher, PostgreSQL và Tesseract có vie/eng trong môi trường người dùng:

```powershell
Set-Location D:\OCR_Quyet_Dinh
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    py -3 -m venv .venv
}
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Script có sẵn: [start_python_windows.bat](../start_python_windows.bat) dùng PostgreSQL cấu hình sẵn; [start_dev_windows.bat](../start_dev_windows.bat) khởi động riêng DB bằng Docker và chạy Python local.

### Tests trong môi trường đã chuẩn bị

Ảnh thật (opt-in; ground truth sáu field đã đối chiếu nằm trong .cache, không đưa lên Git):

```powershell
.\.venv\Scripts\python.exe scripts/verify_system.py --real-image Data/anh.jpg --ground-truth .cache/real-image-phone/ground-truth.json
```

Runner thường không tự đọc ảnh thật khi thiếu flag; bài ảnh thật được báo riêng khỏi số pytest. Full pytest hiện 67 bài, trong đó 10 integration cần URL/marker do runner tạo.

Khuyến nghị chạy kiểm chứng đầy đủ, tự cô lập DB và dừng cluster test:

```powershell
.\.venv\Scripts\python.exe scripts/verify_system.py
```

`pytest -q` trực tiếp sẽ skip 10 integration tests nếu không có marker/URL test. Không lấy DATABASE_URL production để bật chúng; runner tạo URL test và kiểm chứng cluster riêng. Trên máy khác có thể cần đặt OCR_POSTGRES_BIN/TESSERACT_CMD/OCR_TEST_FONT cho tài nguyên test sẵn có.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest -q tests/test_parser.py
.\.venv\Scripts\python.exe -m pytest -q tests/test_export_storage.py
# Cài Playwright dev dependency khi máy chưa có:
npm install
$env:BROWSER_CHANNEL='msedge'
npm.cmd run test:frontend
$env:BROWSER_CHANNEL='chrome'
npm.cmd run test:frontend
```

Test frontend dùng browser đã cài theo channel. Nếu dùng Chromium mặc định, cần browser Playwright tương ứng. Không chạy hai lượt Ctrl+V đồng thời vì dùng clipboard hệ điều hành.

## 9. Resume và khởi động phiên mới

Workaround đã kiểm chứng trong sandbox (state chẩn đoán, không chứa login/history của user):

```powershell
New-Item -ItemType Directory -Path .cache/codex-verification-home -Force | Out-Null
.\\scripts\\codex-project.ps1 -StateDirectory .cache/codex-verification-home --version
```

CLI test cũng kiểm initialize + skills/list với state riêng và nhận đủ 5 skill. CODEX_HOME được chỉ định đúng vai trò cấu hình, chỉ trong process, theo [tài liệu OpenAI](https://learn.chatgpt.com/docs/config-file/environment-variables); không đổi biến hệ thống hoặc sao chép credentials. State gốc còn bị sandbox chặn ghi; không nhầm state chẩn đoán với session cũ.

Resume lịch sử interactive CLI khi lưu phiên còn tồn tại và lỗi home đã được xử lý:

```powershell
Set-Location D:\OCR_Quyet_Dinh
codex resume
# Hoặc tiếp tục phiên gần nhất trong thư mục hiện tại:
codex resume --last
```

Có thể dùng `codex resume SESSION_ID` với ID thực của phiên; không lưu transcript/auth vào Git. Cú pháp được đối chiếu `codex resume --help` 0.169.0 và [tài liệu CLI OpenAI](https://learn.chatgpt.com/docs/cli/reference). Lần này chỉ xác minh help; chưa thử resume interactive. Không bảo đảm lịch sử phiên IDE và CLI dùng chung.

Với session mới, mở folder project trong VS Code/Codex hoặc chạy `codex` từ root và gửi:

> Đọc AGENTS.md và docs/SESSION_HANDOFF.md. Kiểm tra lại Git, source, môi trường và skills liên quan. Tóm tắt việc đã kiểm chứng, blocker và bước tiếp theo phù hợp với yêu cầu của tôi; không sửa database hoặc tự chạy toàn bộ backlog.

Handoff vẫn dùng được khi không còn lịch sử chat; việc đọc/cập nhật được hướng dẫn trong AGENTS.md, không có background service tự resume sau reboot.

## 10. Quy ước cập nhật và logs

- Cuối một giai đoạn có thay đổi đáng kể: cập nhật ngày, phạm vi, file thay đổi, tests/lệnh và trạng thái thực, lỗi/blocker, bước kế tiếp; thêm entry changelog cho thay đổi đã thực hiện. Không đánh dấu hoàn thành chỉ vì hết phiên.
- Giữ thông tin lỗi cũ dưới dạng lịch sử và ghi bằng chứng mới khi trạng thái thay đổi, như việc cài skill. Không dùng changelog để ghi tính năng dự kiến như đã triển khai.
- Runtime/debug logs ở `logs/`, tách khỏi docs; thư mục hiện chỉ có `.gitkeep`, không có log runtime được tạo. Chỉ ghi khi cần chẩn đoán.
- .gitignore bỏ toàn bộ `logs/*` trừ placeholder, bỏ `.cache/`; đã có quy tắc bỏ .env, *.log và storage/images.
- Nếu cần log, chỉ giữ timestamp/level/component/mã lỗi/thời gian đã làm sạch; không dump request body, query có tên nhân sự, raw OCR, ảnh/base64, credentials hoặc connection string. Git ignore không thay thế việc lọc dữ liệu và không tự loại file đã được track.
- Tài liệu version control chỉ ghi tổng hợp đã ẩn dữ liệu; không bật debug/access-log ứng dụng trong nhiệm vụ tài liệu. Kiểm tra lại trước mọi lần stage/commit khi có repository.
