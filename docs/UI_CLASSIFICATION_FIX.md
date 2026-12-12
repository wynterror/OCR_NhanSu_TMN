# Sửa workflow UI và classification — 2026-11-21

## Phạm vi và bằng chứng trước sửa

Đọc AGENTS/handoff/changelog, HTML/CSS/JS, upload API, classifier, hai extractor và tests. Git status/diff không chạy được vì workspace chưa là Git repository; không init/reset. Snapshot source trước sửa: `.cache/ui-classification-fix-source-20261121/`.

Audit LAN thật `.cache/workflow-live-before.json`: ở1366×768, upload bắt đầu y≈969px; DOM history trước upload/result; không có bước classification riêng. CSS/JS200, không console error, primary computed color đúng. Vì vậy không kết luận đây là lỗi404 hoặc mất toàn bộ stylesheet. Shell thiếu Cache-Control và URL asset không version; đây là rủi ro cache đã xác nhận, chưa chứng minh profile browser cụ thể của người dùng giữ bản cũ.

## Root cause theo lỗi báo cáo

| Lỗi | Nguyên nhân đã xác nhận / giới hạn bằng chứng |
|---|---|
| 04 nằm trước01, upload không đầu luồng | DOM đặt history trước wrapper upload; CSS còn order history3/upload4/result5, các số bước bị selector ẩn. Không có card02 độc lập. |
| Bố cục/style không nhất quán | Hai lớp stylesheet cũ/dashboard chồng nhau, selectors/card/order thay đổi nhưng HTML vẫn mang nội dung v0.2. Network assets thực tế200; chưa tái hiện404. |
| Đổi ảnh nhưng type/fields/ID cũ còn | pickFile chỉ đổi preview, không reset current/document_id/fields/raw/lifecycle; mở lịch sử cũng có thể ghép preview ảnh đang chọn với hồ sơ khác. |
| UNKNOWN hiện SUCCESS | Badge chỉ nhìn status SUCCESS, không gate classification_status/type; thiếu state machine và persistence độc lập. |
| Form Điều chuyển trên dữ liệu thiếu type | recordType mặc định TRANSFER_DECISION khi thiếu metadata; không có form gate cho UNKNOWN. |
| Poster thật được báo UNKNOWN | Data/chao_mung.png đã NEW_EMPLOYEE/CONFIRMED trong DB và cả OCR Windows/Docker trước sửa. Browser mới mở đúng persisted sample hiển thị3 trường đúng. Không tái hiện được lỗi này trên mẫu/profile mới; không quy kết classifier ảnh này bị sai. State/default/cache risk được sửa và có regression tái hiện payload mâu thuẫn. |
| Geometry classifier có thể loại tiêu đề | Code thay toàn bộ title text bằng bbox top45%; test chứng minh tiêu đề đã OCR nhưng nằm ngoài vùng giả định bị mất, hoặc conflict bị che. Sửa dùng cả text và geometry, không bỏ bằng chứng. |
| Thiếu workflow rõ ràng | UI chưa tách bước phân loại; manual form xuất hiện dù type đã confirmed, lưu ảnh tự động và OCR status chưa được giải thích độc lập. |

## Cấu trúc và state mới

DOM thật là4 section trực tiếp:01 Tải ảnh →02 Tự động phân loại →03 Kết quả/chỉnh sửa →04 Lịch sử cuối main. Không CSS order để đảo luồng. Header gọn, stats thu trong details, upload xuất hiện đầu viewport desktop. Một bảng lịch sử duy nhất. Stylesheet được viết lại theo design tokens/spacing/card/radio/dialog/responsive, không giữ các override order cũ.

State machine: EMPTY, IMAGE_SELECTED, CLASSIFYING, CLASSIFICATION_REVIEW, EXTRACTING, OCR_REVIEW, READY_TO_SAVE, SAVING, SAVED, ERROR. Tách document_type/classification_status/extraction_status/persistence_status/revocation_status/document_id. Backend vẫn OCR+classify+extract trong một request và tự lưu ảnh/nháp; không giả progress từng bước máy chủ. EXTRACTING là giai đoạn xử lý response, không animation mô phỏng OCR lần hai. Nhãn Đã lưu không đồng nghĩa trường đã xác minh.

Ảnh mới hợp lệ xóa current/ID/type/source/fields/lifecycle. Decode dùng selectionVersion; request có revision guard; thay ảnh/mở hồ sơ bị chặn khi đang ghi/nhận diện để tránh race. Lịch sử xóa pending image không liên quan. Khi có hồ sơ hiện tại, nút Nhận diện không gửi lại ảnh cũ; phải chọn ảnh mới.

Type thiếu/không hợp lệ/classification mâu thuẫn → REVIEW, không giả định Điều chuyển, không render form hoặc SUCCESS. Confirmed NEW_EMPLOYEE chỉ3 ô họ tên/chức vụ/ngày gia nhập, không Điều1/phone/projects. Confirmed transfer vẫn6 trường và source Điều1. Có nested extracted_data adapter, không lấy trường từ loại khác. Manual chỉ cho UNKNOWN nháp hợp lệ; verified legacy thiếu type yêu cầu đối chiếu dữ liệu, giữ guard không tự reclassify bản đã xác minh.

API thêm extraction/persistence/revocation/workflow status độc lập nhưng giữ legacy status. Dữ liệu persisted không bị tự sửa khi duplicate hoặc khi serializer phát hiện mâu thuẫn. Không migration/schema hoặc đổi thuật toán parser/OCR; SHA file app/parser.py và app/ocr.py giữ nguyên.

Shell dùng Cache-Control:no-store và query asset hash chung16 ký tự cho JS/CSS mỗi release. Không yêu cầu người dùng đoán phiên bản asset, không thêm framework/service worker.

## Kiểm thử và ảnh thật

Baseline chạy lại180 PASS private PostgreSQL18 và31 browser tests trước sửa. Suite sau sửa186 PASS/0 FAIL/ERROR/SKIP trên PG18 test riêng. PostgreSQL17.12 restore/idempotent migration/rollback boot và suite186 PASS tại `.cache/system-verification-e4590940ee9c480b81e42bd00ce67121/`. Lượt PG17 trước185 PASS/1 FAIL do child.pid chưa được tạo trước deadline3s trong test process tree; chạy lại tuần tự PASS, không đổi timeout/guard hoặc bỏ test. Còn TestClient deprecation warning.

Edge final43 PASS; Chrome final43 PASS,0 FAIL/SKIP trên cùng source cuối. Tests gồm DOM/visual order, reset state/ID, unknown+SUCCESS, legacy missing type, nested employee response, manual extraction response, duplicates/revoked, out-of-order image decode, CSS200/computed styles/duplicate IDs, save/clipboard/date/lifecycle. Browser dùng API mock, không gọi đó là DB integration.

Visual trước: `.cache/ui-classification-visual-before/`; sau: `.cache/workspace-screenshots-msedge/`, `...-chrome/` và `.cache/workflow-visual-after-msedge/`, `...-chrome/`.4 viewport1920×1080/1366×768/768×1024/390×844; screenshots chỉ fixture giả lập, không đưa portrait/dữ liệu thật vào tài liệu Git.

Bản archive để so sánh không bị lần test sau ghi đè: `.cache/ui-classification-visual-after/` gồm4 viewport và employee-result/classification-review full-page. Archive trước nằm `.cache/ui-classification-visual-before/`.

Hai ảnh thật được kiểm chứng bằng probe Docker riêng: network none/rootfs read-only/chỉ mount Data readonly/không DB hoặc app startup. Report trước `.cache/workflow-samples-before-7363c602138d4ef6ad0240caa485fe18/summary.json`: anh.jpg→TRANSFER_DECISION, parser trước-sau bằng nhau; chao_mung.png→NEW_EMPLOYEE. Không upload hoặc thu hồi hai ảnh thật để test.

Phân loại đúng không có nghĩa OCR đúng toàn bộ dấu: poster thật còn mất dấu trong họ tên/chức vụ ở output Tesseract. Không tự sửa/đoán chữ hoặc hardcode tên; phải đối chiếu ảnh trước khi sử dụng. Không thay engine/preprocessing chỉ để chữa classification đang đúng. Raw OCR/fields thật chỉ lưu private `.cache`, không đưa vào docs.

## Readiness và triển khai

Backup mới `.cache/deployment-backup-20261121T024931Z-5c7b10e8`:21 hồ sơ/22 file (21 ảnh+placeholder), cả audit fingerprint, không ghi đè backup trước. SHA dump `186a0f9afaddb385fdf8c4f42094cb80cf065d9393a918b9249c3cdee5ae2e48`. Rollback config/UID/runtime boot thật PASS; source image rollback giữ local, không ENV secrets trong report.

READY `.cache/workflow-fix-ready-20261121.json` đã PASS trước rollout, hiện stale sau khi app đổi. Pipeline deploy_workspace giữ operation lock/rollback/data guard, chỉ rebuild app --no-deps. Bổ sung nghiệm thu DOM01–04/typed form/cache headers/versioned assets/computed styles và classification hai ảnh thật bằng readonly probe trước SUCCESS. DB/volumes/storage/audit được giữ nguyên; synthetic lifecycle chỉ trên bản ghi riêng.

### Rollout đã nghiệm thu — SUCCESS

Report `.cache/deployment-result-20261121-095957-12e56ca4.json`. App container `d22f473bc821`, image `sha256:e23334e0f1643de5e667730ae88f87c4abf5f335abebfcb0e7b1f8c46d37aaec`. LAN health200/v0.3.1, PostgreSQL17.12 Healthy. DB container `2ebebb0be61b` và volume `ocr_quyet_dinh_pg_data` giữ nguyên; không migration/schema mới.

Real API synthetic transfer/welcome, browser LAN synthetic lifecycle, Excel3 sheets, workflow/asset acceptance và readonly real-image probe đã PASS. Final runtime scan0 ERROR/CRITICAL/Traceback. Rollback image retained local: `ocr-quyet-dinh:before-revocation-20261121-100012-3cec8a4b`, ID `sha256:b143854081469c1bc1aadd129c968744caf16f22568266ac6dae304422eef22d`; guard vẫn giữ, không reset database/volumes.

Audit độc lập `.cache/workflow-fix-final-audit.json` PASS: giữ fingerprint của21 hồ sơ/17 audit/22 file cũ. Thêm2 fake retained revoked, hiện23 hồ sơ/23 audit/11 revoked; XLSX có12 Điều chuyển eligible và0 Nhân viên mới vì các bản loại này hiện đã thu hồi. Không dùng hồ sơ thật để thử thu hồi/khôi phục.

Audit readonly đúng poster đã lưu qua Edge `.cache/workflow-live-after.json`: upload y164px thay vì969, DOM upload/classification/result/history; CSS/JS200/versioned, no-store HTML, không console error; hiển thị NEW_EMPLOYEE với đúng3 ô họ tên/chức vụ/ngày gia nhập, title source không phải Điều1. Poster này đã thu hồi trước rollout, giữ nguyên revoked/metadata anchors-v1, không tự khôi phục hoặc phân loại lại.

Real-image probe dùng image mới: `.cache/workflow-samples-deployed-763a6aab43a7478cbd7a7a1f5e9d38b9/summary.json`, anh.jpg→TRANSFER_DECISION/CONFIRMED (~1.51s), chao_mung.png→NEW_EMPLOYEE/CONFIRMED (~0.84s); parser transfer unchanged, probe stopped. Đây là classification đúng trên2 mẫu, không tuyên bố accuracy mọi field/corpus.

Prototype vẫn chỉ nội bộ, chưa auth/HTTPS; nghiệm thu LAN bằng browser máy chủ, không claim máy/VLAN khác. Mở lại hoặc reload trang để lấy shell/asset release mới. Các lần deploy tiếp cần backup/rollback/READY mới; không chạy lại READY cũ. Khi cần rollback, chỉ xem xét đúng image v0.3 đã giữ ở phiên này, giữ schema/dữ liệu/audit và data guard; không dùng tag v0.2 hoặc restore đè backup cũ. Ưu tiên fix forward nếu dữ liệu đã phát sinh.

## File sửa

`static/index.html`, `static/style.css`, `static/app.js`, `app/main.py`, `app/document_classifier.py`, `tests/frontend.test.cjs`, `tests/test_document_classifier.py`, `tests/test_system_integration.py`, `scripts/deploy_workspace.ps1`. Thêm `scripts/audit_workflow_ui.cjs`, `scripts/verify_workflow_samples.py`; cập nhật README/handoff/changelog/verification và tài liệu này. Không sửa parser/OCR engine/extractor nhân viên mới/schema/database credentials/Compose/firewall/skills.
