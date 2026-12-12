# Cấp bậc Nhân viên mới — tmn-grade-v2

## Quy trình sử dụng

Giữ thứ tự 01 Tải ảnh → 02 Phân loại → 03 Kiểm tra/lưu → 04 Lịch sử.
NEW_EMPLOYEE có bốn trường nghiệp vụ: Họ tên, Chức vụ, Cấp bậc, Ngày gia nhập.
Desktop có ảnh đối chiếu và form hai bên; mobile xếp một cột. Nút xem khung
thông tin và ảnh gốc vẫn dùng trình xem ảnh có phóng to.

1. Upload/kéo thả/Ctrl+V, kiểm tra loại tài liệu và OCR trong ảnh gốc/ROI.
2. Cấp bậc chỉ được đề xuất từ chức vụ đủ bằng chứng. Không suy ra từ thiết kế
   poster, ảnh chân dung, tuổi, kinh nghiệm hoặc tên nhân viên.
3. Kiểm tra đề xuất, hoặc chọn thủ công trong dropdown mười mã cấp.
4. Nhấn **Xác nhận cấp bậc**, rồi **Lưu thay đổi**. Xác nhận trên form là thay đổi
   chưa lưu; chỉ response thành công từ PostgreSQL mới là dữ liệu đã lưu.
5. Có thể lưu bản nháp khi còn thiếu trường/cấp bậc. Lựa chọn cấp bậc chưa xác
   nhận không được áp dụng như một chỉnh sửa cấp bậc đã xác nhận.

SUGGESTED khác CONFIRMED. REVIEW là chưa đủ bằng chứng hoặc cần xác nhận lại.
Chức vụ thay đổi sẽ tính đề xuất mới; cấp đã chọn MANUAL được giữ nhưng mất
xác nhận khi cơ sở chức vụ đổi. Phải xác nhận lại trước khi xuất chính thức.
OCR chạy lại không ghi đè cấp MANUAL. Không dùng kết quả hồ sơ khác để điền.

## Quy tắc

| Cấp | Chức danh/cụm chính thức |
|---|---|
| 1 | Tổng Giám đốc; Phó Tổng Giám đốc |
| 2A | Ban Trợ lý; Ban Giám đốc Điều hành — chỉ khớp nguyên nhóm tổ chức |
| 2B | Giám đốc Dự án; Giám đốc Chiến lược |
| 2C | Quản lý Dự án; Trưởng phòng; Trưởng ban |
| 2D | Chỉ huy trưởng; Phó phòng; Phó ban; Thư ký TGĐ; Chuyên viên cấp cao |
| 3A | Trưởng bộ phận; Chỉ huy phó |
| 3B | Chuyên viên chính; Trưởng nhóm |
| 4A | Chuyên viên; Giám sát chính |
| 5 | Cán bộ nhân viên; Nhân viên thông thường gồm Nhân viên QA - QC và Nhân viên giám sát |
| 6 | Bảo vệ; Nhân viên bảo vệ; Tạp vụ; Lái xe; Tổ trưởng tay nghề cao |

Không gán mã cho Hội đồng quản trị. “Giám đốc”, “Trợ lý”, chức danh
không dấu hoặc mâu thuẫn cấp → REVIEW.
Khớp Unicode NFC/casefold, nguyên cụm có ranh giới từ, chức danh cụ thể trước
chức danh chung. Không fuzzy matching hoặc tự sửa dấu. Cụm vai trò phải bắt
đầu chức vụ; tên vai trò được nhắc trong “trợ lý …” không trở thành vai trò chính.

## API, dữ liệu và audit

Đề xuất được chọn sẵn. Khi đổi chức vụ sau khi đã xác nhận cấp, giao diện
giữ mã cũ và cho phép áp dụng đề xuất mới một cách tường minh.

`app/employee_grade.py` độc lập OCR. `classify_employee_grade` chỉ trả SUGGESTED
hoặc REVIEW; không có nhánh tự trả CONFIRMED. Đề xuất từ OCR cần ROI đã xác minh
và `field_review.chuc_vu=false`. Khi người dùng sửa chức vụ, preview là đề xuất
từ nội dung đang nhập, chưa thay đổi database.

- `POST /api/employee-grade/suggest`, JSON `{"chuc_vu":"Chỉ huy trưởng"}`.
- `PATCH /api/documents/{id}` nhận các trường OCR tương ứng loại tài liệu.
  Xác nhận kèm `"grade":{"cap_bac":"2D","confirm":"suggestion"}`;
  override dùng `confirm="manual"`. Server tính lại mapping, kiểm mã và cơ sở.
- Không nhận `grade_status`, `grade_source`, `matched_rule`, `mapping_version`
  do client tự gán. PATCH chỉ cập nhật trường đã gửi; có khóa hàng chống xung
  đột với thu hồi. Bản ghi đã thu hồi trả409 cho chỉnh sửa.
- `GET /api/documents/{id}` có `grade_history` tối đa100 sự kiện gần nhất.

Migration3 là expand nullable năm cột grade và tạo `document_grade_events`.
Không backfill, không đổi UUID/SHA/ảnh/OCR JSON hoặc lịch sử thu hồi của hồ sơ
cũ. Có CHECK cho mã, trạng thái, nguồn và cấp CONFIRMED không rỗng. Các thay đổi
chức vụ/cấp được ghi previous/current cùng transaction; actor luôn NULL vì
prototype chưa có xác thực. Đây chưa phải audit có danh tính/chống giả mạo.

## Lịch sử và Excel

Lịch sử Nhân viên mới có tám cột: STT, tên, chức vụ, ngày gia nhập, cấp bậc,
trạng thái, ảnh gốc, thao tác. Giữ tìm kiếm, hiệu lực, thu hồi/khôi phục và paging.
Chưa thêm bộ lọc cấp bậc để giữ thanh lọc gọn.

Workbook vẫn đúng ba sheet: Bổ nhiệm trống, Điều chuyển7 cột không đổi,
Nhân viên mới5 cột (STT/tên/chức vụ/ngày gia nhập/cấp bậc). Ngày là Excel date
với `dd/mm/yyyy`, cấp dạng “Cấp 2D”. Không Email, không ngày sinh thay ngày gia
nhập. Chỉ xuất active, classification CONFIRMED, OCR SUCCESS/VERIFIED; riêng
nhân viên mới phải có cấp hợp lệ và grade CONFIRMED. Legacy grade NULL không
tự được xuất chính thức. Copy TSV Nhân viên mới5 cột, Điều chuyển7 cột.

## Kiểm chứng và nâng cấp an toàn

Chạy `scripts/verify_system.py` cho DB/storage riêng. Trước rollout cần backup
mới, restore/migrate hai lần trên PG17 riêng và xác minh hồ sơ/ảnh cũ, boot
rollback trên bản sao, runtime rollback probe, READY và private candidate proof.
`verify_candidate_runtime.py` kiểm Linux OCR/API thật, xác nhận/override/audit
grade, duplicate, revoke/restore, XLSX và ảnh trong DB/storage riêng. Không thêm
test record vào production. `deploy_revocation.ps1 -CandidateProof ...` deploy
đúng image đã kiểm, chỉ service app, nghiệm thu live GET/SELECT.

Nếu cần rollback, dùng tag/image ID trong metadata `.cache/rollout-*` và Compose
override chỉ service app, `up -d --no-build --pull never --no-deps app`. Giữ schema
cộng thêm; không downgrade/drop cột hoặc restore đè database đang có dữ liệu mới.
Giữ backup, rollback image và metadata ở host an toàn; không push image commit
có môi trường runtime. Không tái sử dụng READY sau source/data/container đổi.

Prototype nội bộ chưa có authentication/authorization/HTTPS. Chưa phù hợp
Internet; không coi các kiểm tra cùng nguồn là phân quyền.

## Kết quả nghiệm thu 2026-11-27

**SUCCESS** tại `http://192.168.2.188:8001`, health0.4.0, schema3, image
`sha256:7b86690ef1ecae8dfb15f25b33a7cc862477786e85784758ea713f269b448c02`.
Production trước rollout thực tế là0.3.2, dù source/handoff baseline0.3.3.
Chỉ đổi service app bằng exact candidate đã kiểm. PostgreSQL17.12 Healthy và
container/volume cũ giữ nguyên.43 hồ sơ,35 audit thu hồi,44 file ảnh nguyên
fingerprint/SHA; grade của hồ sơ cũ vẫn NULL, grade audit0. Không ghi dữ liệu
nhân sự hoặc fake test vào production. Nghiệm thu live chỉ GET/SELECT.

| Bài kiểm chứng | Kết quả thực tế |
|---|---|
| Baseline trước sửa | 253 pytest PASS |
| Full cuối, PostgreSQL17.12 riêng | 321 PASS,0 FAIL/ERROR/SKIP;276 unit/regression+45 integration |
| Targeted grade/Excel/candidate guard | 69 PASS |
| Frontend Edge / Chrome, API mock | 49 PASS /49 PASS,0 FAIL mỗi browser |
| Edge thật + Linux API + PG17 test mới | PASS upload/OCR/grade/manual/audit/history/Excel/lifecycle/duplicate/ảnh |
| Backup restore, migration hai lần, không backfill | PASS,43 ảnh tham chiếu verified |
| Rollback image/runtime/boot trên bản sao | PASS Docker thật |
| Live Edge / Chrome qua LAN URL trên máy chủ | PASS,4 fields/ROI/focus/assets200/0 JS errors |
| Runtime Docker | Không severe ERROR/Traceback trong cửa sổ nghiệm thu |
| PS5.1 parse / compileall / pip check | PASS |

Full cuối: `.cache/system-verification-9f0a2bbd385b4ce78fe579f1bd10c887`.
Full trước deploy: `.cache/system-verification-7c980be0fa5b42a58f4d3eb75d891549`.
Không cộng lượt chạy lặp thành số test mới. Các integration API có OCR stub để
kiểm persistence được phân biệt với Tesseract thực ở candidate/E2E/image probes.

OCR regression:5 ảnh thật gồm4 poster đầy đủ và1 Quyết định, không ghi DB.
Windows/Linux cùng12 giá trị poster, name2/4/job4/4/date4/4 và cả4 REVIEW; Điều1
không đổi. Các module OCR/classifier/extractor/ROI/ranking/document_processing
nguyên SHA so với snapshot. Đây không phải cải thiện OCR accuracy hoặc corpus
đủ lớn để claim độ chính xác tổng quát;2 tên vẫn cần chủ dữ liệu đối chiếu.

Ảnh trước (fixture giả lập):
[desktop](../.cache/grade-ui-before-desktop.png),
[mobile](../.cache/grade-ui-before-mobile.png).
Ảnh sau từ browser/API/PG17 thật, hoàn toàn dữ liệu giả lập:
[desktop](../.cache/grade-browser-a7e376e76e024544bb33b0f6d6f4c590/desktop.png),
[tablet](../.cache/grade-browser-a7e376e76e024544bb33b0f6d6f4c590/tablet.png),
[mobile](../.cache/grade-browser-a7e376e76e024544bb33b0f6d6f4c590/mobile.png).
Artifact nằm trong cache bị Git ignore, không nhúng ảnh nhân sự vào tài liệu.

Backup: `.cache/deployment-backup-20261127T083142Z-5bfc96d3`, custom dump SHA
`9f082d0eee7fe37b3c1811388fb8ac9677a1f660dbfc6d746ffe4d2e91234495`.
Proof: `.cache/grade-candidate-proof-final.json`,
`.cache/grade-real-browser-acceptance.json`, `.cache/grade-deployment-result.json`,
`.cache/grade-live-ui-final.json`, `.cache/grade-live-ui-chrome.json`.
Rollback giữ local: `ocr-quyet-dinh:before-revocation-20261127-155436-05e4c11c`;
metadata `.cache/rollout-20261127-155436-05e4c11c/before.json`. Không dùng lại READY.

Lỗi trung gian đã sửa/xử lý: assertions cũ còn4 cột; host browser không tới được
Docker internal network (stack test đổi bridge riêng, DB không publish/app chỉ
localhost); probe LAN đầu dùng legacy fake thiếu ROI (đổi sang fake verified ROI);
metadata báo cáo deployment còn nhãn cứng2/4 (đổi sang schema/header thực3/5).
Lượt chốt thêm gặp Docker hết address pools; chỉ gỡ đúng mạng không endpoint của
lượt browser test thất bại do phiên này tạo, giữ mọi container/volume/dữ liệu;
chạy lại full PG17 đạt321. Không xóa network/DB/volume production.

### File tạo/sửa trong giai đoạn này

25 file đối chiếu snapshot `.cache/grade-baseline-20261127`; không có Git repo
để đưa ra git diff/commit. Không ghi đè thay đổi từ các giai đoạn trước.

- Backend: [employee_grade.py](../app/employee_grade.py) mới;
  [db.py](../app/db.py), [schema_migrations.py](../app/schema_migrations.py),
  [main.py](../app/main.py), [excel.py](../app/excel.py).
- Frontend: [index.html](../static/index.html), [app.js](../static/app.js),
  [style.css](../static/style.css).
- QA/deployment: [run_grade_browser.py](../scripts/run_grade_browser.py) và
  [verify_grade_browser.cjs](../scripts/verify_grade_browser.cjs) mới;
  [audit_workflow_ui.cjs](../scripts/audit_workflow_ui.cjs),
  [check_candidate_proof.py](../scripts/check_candidate_proof.py),
  [check_deployment.py](../scripts/check_deployment.py),
  [verify_candidate_runtime.py](../scripts/verify_candidate_runtime.py),
  [verify_postgres17_backup.py](../scripts/verify_postgres17_backup.py).
- Tests: [test_employee_grade.py](../tests/test_employee_grade.py) mới;
  [test_workspace_excel.py](../tests/test_workspace_excel.py),
  [test_system_integration.py](../tests/test_system_integration.py),
  [test_candidate_proof.py](../tests/test_candidate_proof.py),
  [frontend.test.cjs](../tests/frontend.test.cjs).
- Tài liệu: [README.md](../README.md), tài liệu này,
  [SESSION_HANDOFF.md](SESSION_HANDOFF.md), [CHANGELOG.md](CHANGELOG.md),
  [SYSTEM_VERIFICATION.md](SYSTEM_VERIFICATION.md).

Các helper/snapshot/log/screenshots `.cache` không vào production package;
Dockerfile chỉ COPY app/static/models/requirements và `.dockerignore` loại cache.
Dockerfile, Compose, requirements và Agent Skills không sửa.
