# OCR Workspace v0.3 — kiến trúc và vận hành

**Checkpoint mới v0.3.1:** xem [UI_CLASSIFICATION_FIX.md](UI_CLASSIFICATION_FIX.md). Workflow nay DOM01 upload→02 classification→03 result/save→04 history, state độc lập/reset ảnh mới và versioned assets. Đã deploy/accept thật health v0.3.1; tests186 PG17 và43 mỗi browser. Data/chao_mung.png đã có ảnh thật, phân loại đúng; dấu OCR tên/chức vụ vẫn cần review. Những mục v0.3 thiếu poster thật hoặc dashboard order bên dưới là lịch sử trước bản sửa, không mô tả layout hiện tại.

Cập nhật 2026-11-21. Prototype nội bộ chưa có authentication/authorization/HTTPS; không triển khai Internet. Người thao tác chưa xác minh nên actor vẫn NULL. Không ghi dữ liệu nhân sự hoặc ENV vào tài liệu/log được version control.

## Luồng xử lý và classifier

Upload/kéo thả/Ctrl+V → validate/hash → duplicate trả nguyên hồ sơ → lưu ảnh gốc → Tesseract vie+eng một lần → classifier → đúng một extractor → PostgreSQL → kiểm tra → Excel.

`app/parser.py` và `app/ocr.py` giữ nguyên SHA so snapshot trước nâng cấp; không đổi engine/PSM/crop/preprocessing Điều chuyển. OCR giữ timeout50s; coordinator giới hạn2 tác vụ mỗi process, chờ3s rồi503. Không giữ DB transaction xuyên OCR.

Classifier chuẩn hóa dấu/case/spacing, so tiêu đề “Về việc điều chuyển công tác” hoặc “Chào mừng nhân sự mới”, similarity ≥0.90. Không hardcode tên/màu/portrait/logo. Title dừng trước các điều; bbox phần trên chỉ hỗ trợ khi chưa có ranh giới. Điều1 điều chuyển với cấu trúc Quyết định có thể corroborate tiêu đề mờ; “QUYẾT ĐỊNH” đơn độc không đủ. Mâu thuẫn/thiếu bằng chứng → UNKNOWN/REVIEW, không gọi extractor. Confidence lexical không phải xác suất hay accuracy; evidence cấu trúc/manual không gán xác suất giả.

Metrics gồm OCR/classification/extraction/processing milliseconds, số OCR passes và extractor version. Processing không tính upload/đợi slot/DB/HTTP.

## Extractor và dữ liệu

- Điều chuyển dùng nguyên parser Điều1 với6 trường, không điền từ Điều2/3/chữ ký hoặc nhầm ngày sinh.
- Nhân viên mới chỉ họ tên/chức vụ/ngày gia nhập; anchor ANH:/CHỊ:/HỌ TÊN:, CHỨC VỤ, Ngày gia nhập có biến thể không dấu/xuống dòng. Giữ QA - QC; ngày / - . hoặc “tháng/năm”; thiếu/mâu thuẫn/ngày sai → null/REVIEW. Không tự sửa chữ/dấu hoặc dùng ngày sinh/ngày hiện tại.
- Mean confidence <65 hoặc token thuộc trường nhân sự <75 → REVIEW. Đây là ngưỡng bảo thủ chưa hiệu chỉnh trên corpus poster thật; confidence cao không bảo đảm chữ đúng.
- Poster chỉ lưu source3 trường cần thiết, không ngày sinh/điện thoại/email/kinh nghiệm. UNKNOWN giữ ảnh/metadata để xác nhận loại, không giữ OCR cá nhân không cần thiết. Không có Email nghiệp vụ.

## API và schema migration2

Giữ upload/detail/image/PATCH/revoke/restore. Thêm `/api/statistics`, filter `document_type`, pagination `offset`, độc lập `state=active|revoked|all`. Stats gồm toàn bộ tài liệu đã lưu, cả nháp/thu hồi, không phải số đã xác minh.

Response thêm `document_id`, `document_type`, `classification_status`, `classification`, `ocr_status`, `review_required`, `extracted_data`, `processing_metrics`; giữ6 key phẳng Điều chuyển. PATCH chỉ nhận trường đúng loại, validate độ dài/ngày ISO; UNKNOWN cần xác nhận loại trước khi sửa.

`POST /api/documents/{doc_id}/classify`: chỉ `document_type=TRANSFER_DECISION|NEW_EMPLOYEE`, header `X-OCR-Action: confirm`/cùng nguồn. Không nhận client audit/actor/status. Chỉ nháp chưa VERIFIED/chưa thu hồi. OCR ngoài transaction, sau đó row lock/check `updated_at` chống race. Xác nhận loại không đồng nghĩa xác minh trường.

| Cột cộng thêm | Kiểu / mặc định |
|---|---|
| document_type | VARCHAR(32), NOT NULL, UNKNOWN |
| classification_status | VARCHAR(12), NOT NULL, REVIEW |
| classification_json | JSONB, NOT NULL, {} |
| processing_metrics | JSONB, NOT NULL, {} |
| ngay_gia_nhap | DATE, nullable |

Index loại/thu hồi/ngày tạo. Backfill chỉ metadata mới khi có bằng chứng Điều chuyển hoặc VERIFIED cũ có source Điều1; không chắc giữ UNKNOWN/REVIEW. Không đổi business fields, timestamps, SHA, OCR JSON, lifecycle/audit cũ. Upgrade idempotent/transaction/advisory lock/lock_timeout; không phải Alembic, không destructive downgrade.

Ảnh vẫn `storage/images/YYYY/MM/`, không BYTEA/base64. Duplicate không OCR/phân loại/khôi phục lại. Soft delete giữ trạng thái OCR độc lập, bản revoked không sửa được.

## Excel và TSV

API export đổi có chủ đích thành đúng thứ tự:

1. `Bổ nhiệm`: hoàn toàn trống, không header/dữ liệu đoán.
2. `Điều chuyển`: STT, HỌ TÊN, CHỨC VỤ, SỐ ĐIỆN THOẠI, CÔNG TRÌNH HIỆN TẠI, CÔNG TRÌNH ĐIỀU CHUYỂN, NGÀY ĐIỀU CHUYỂN.
3. `Nhân viên mới`: STT, HỌ TÊN, CHỨC VỤ, NGÀY GIA NHẬP.

Chỉ active+CONFIRMED+SUCCESS/VERIFIED. UNKNOWN/REVIEW chưa xác minh không xuất. STT riêng, freeze A2, auto-filter/width; native Excel dates dd/mm/yyyy, phone string giữ0 đầu, inline text không công thức. Helper legacy `build_xlsx` giữ contract một sheet, API dùng `build_workspace_xlsx`. Không thêm runtime dependency, openpyxl dùng QA.

XLSX gồm cả hai loại theo tìm kiếm, không theo tab. Copy toàn bộ cần chọn Điều chuyển/Nhân viên mới, TSV7/4 cột, giữ cột trống/làm phẳng tab-newline, recheck hiệu lực server. Khi dán TSV, định dạng cột điện thoại Excel đích là Text tránh auto-conversion; XLSX đã kiểm kiểu chuỗi. Chưa điều khiển Excel desktop để chứng minh hành vi paste.

## UI và QA

Vanilla dashboard có sidebar,4 stats API thật, tab loại độc lập segmented hiệu lực/dropdown mobile, table theo loại, pagination50 dòng, menu “•••”. DOM theo thứ tự hiển thị; native radio/fieldset/legend/dialog, focus/Escape/live status, lỗi ngày có mô tả, reduced motion/forced colors, vùng cuộn có nhãn. Viewer zoom/fit/pan; giữ drag/drop/Ctrl+V/TIFF fallback/object URL cleanup. Không framework mới/đăng nhập giả.

- Baseline chạy lại141 PASS trên PostgreSQL18 test riêng.
- Sau nâng cấp **180 PASS/0 FAIL/ERROR/SKIP trên PostgreSQL17.12 riêng**, restore/migrate backup populated/idempotence/storage/API/lifecycle/schema2. **31 browser tests PASS mỗi Edge157/Chrome157**; browser thật/API mock, DB integration báo riêng.
- Screenshot fixture giả lập: `.cache/workspace-screenshots-msedge/`, `...-chrome/`, 1920×1080/1366×768/768×1024/390×844, không page overflow.
- PS5.1 parse/pip check/compileall PASS. Một pytest trực tiếp gặp ACL TEMP21 setup errors; rerun basetemp workspace68 PASS. Còn TestClient/httpx deprecation warning.
- `Data/anh.jpg` thật: TRANSFER_DECISION, parser trước/sau bằng nhau;6 trường đối chiếu ảnh đúng riêng mẫu này. ~1.94s, sampled Python+children peak~164MiB.
- Poster local **giả lập**: NEW_EMPLOYEE, tên/ngày đúng, chức vụ “sw” sai → REVIEW do token confidence70, không tự sửa. ~0.46s/~112MiB. Không có poster thật, chưa CER/WER/corpus accuracy. Working set Windows lấy mẫu50ms có thể bỏ lỡ peak.
- Container Linux có kết quả OCR khác Windows; live fake poster xác minh type/tên/ngày, chỉnh chức vụ fixture rõ ràng trước kiểm Excel, không claim engine role exact match.

## Deployment thật và bảo toàn dữ liệu

**SUCCESS 2026-11-21**, `.cache/deployment-result-20261121-091616-f9dbc133.json`. App `1adc8b63595e`, image `sha256:6f3918397d8d729c0955c2b7e5071177f59786d03f2d2daac9048400ee8b75d8`. PostgreSQL17.12 Healthy, DB container/volume không recreate. LAN health v0.3.0/OpenAPI classify/revoke/restore/statistics.

Backup `.cache/deployment-backup-20261121T020157Z-566e9d54`:18 hồ sơ/19 file (18 ảnh+placeholder)/10 audit. Dump SHA256 `914b0eb9e9ecc6bf4fcc6adecd907ae7bfef8db2ddd4a3840018bd763c55bec2`. Restore/migrate PG17/rollback boot riêng PASS. UID/GID probe thật giữ ID/tag/source label/ENV/startup guard, không bỏ mismatch null/empty User.

Audit độc lập `.cache/workspace-final-audit-20261121.json` PASS:18 hồ sơ/10 audit/19 file cũ giữ fingerprint. Thêm đúng2 fake retained revoked, hiện20 hồ sơ/16 audit/8 revoked. XLSX LAN3 sheet,12 hàng Điều chuyển hợp lệ/0 nhân viên mới do fake revoked. Browser LAN máy chủ xác minh dialog/lý do bắt buộc/restore/revoke; zero severe runtime lines. Chưa claim máy khác/VLAN khác.

## Vận hành và rollback

Test local riêng: `.\.venv\Scripts\python.exe scripts/verify_system.py`. Benchmark không DB: `scripts/benchmark_workspace.py`, OCR thật chỉ `.cache`. Audit: `scripts/audit_workspace.py --deployment-report <report-thật> --report <.cache/report-mới.json>`.

Deploy tiếp cần backup/rollback/READY **mới**, `verify_rollback_runtime.py`, restore/migrate/boot `verify_postgres17_backup.py`, full tests và `check_readiness.py`; sau đó PowerShell5.1 `scripts/deploy_workspace.ps1 -Readiness <READY-mới> -Backup <backup-mới>`. Script operation lock/revalidation chỉ rebuild app `--no-deps`, migration startup, nghiệm thu fake transfer/welcome/LAN/Excel. Exception ghi FAILED/stage, chỉ SUCCESS sau nghiệm thu. READY trước rollout nay stale.

Không `down -v`, reset/restore production để thử. Source snapshot cũ `.cache/workspace-upgrade-source-20261121T084410`. Rollback image/report giữ local, có thể chứa ENV nhạy cảm, không push/share công khai. Backup nên copy đến nơi IT quản lý.

Rollback v0.2 không hiểu nhân viên mới: không quay image mù sau phát sinh hồ sơ mới. Guard cũ từ chối khi có lifecycle history; khi lỗi giữ dữ liệu, ưu tiên fix forward hoặc IT/operator đánh giá compatibility trên bản sao trước thay riêng app bằng tag đã kiểm chứng. Không downgrade schema/restore đè DB.

Chưa làm: corpus poster thật/ground truth/confidence calibration, auth/HTTPS/DNS, kiểm thử máy/VLAN được IT duyệt, backup ngoại vi. Bổ nhiệm tương lai cần đặc tả/mẫu/extractor/migration/regression riêng; hiện không cho manual chọn hoặc tạo dữ liệu đoán.

## File đã thêm/sửa trong giai đoạn này

- Thêm backend: `app/document_classifier.py`, `app/document_processing.py`, `app/new_employee_extractor.py`.
- Sửa backend: `app/main.py`, `app/db.py`, `app/schema_migrations.py`, `app/excel.py`.
- Sửa frontend: `static/index.html`, `static/style.css`, `static/app.js`.
- Thêm scripts: `scripts/benchmark_workspace.py`, `scripts/deploy_workspace.ps1`, `scripts/accept_workspace_employee.py`, `scripts/check_workspace_lan.cjs`, `scripts/audit_workspace.py`.
- Sửa scripts: `scripts/backup_deployment.py`, `scripts/verify_postgres17_backup.py`, `scripts/check_deployment.py`, `scripts/check_readiness.py`, `scripts/accept_deployment.py`.
- Thêm tests: `tests/test_document_classifier.py`, `tests/test_document_processing.py`, `tests/test_new_employee.py`, `tests/test_workspace_excel.py`.
- Sửa tests: `tests/test_system_integration.py`, `tests/frontend.test.cjs`.
- Tài liệu: thêm `docs/OCR_WORKSPACE.md`, cập nhật `README.md`, `docs/SESSION_HANDOFF.md`, `docs/CHANGELOG.md`, `docs/SYSTEM_VERIFICATION.md`.

Không sửa `app/parser.py`, `app/ocr.py`, requirements, Dockerfile/Compose, skills hoặc credentials.
