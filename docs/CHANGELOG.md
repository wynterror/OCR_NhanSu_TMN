# Changelog

## 2026-12-12 — v0.6.10 Phase 1: Đọc lại thông tin còn thiếu (xem trước, chọn từng trường)

- Đã triển khai lên LAN; migration 12 chạy khi khởi động; hậu kiểm chỉ đọc PASS; không tự bổ sung hồ sơ nào.
- `POST /api/documents/{id}/reread-preview`: OCR lại ảnh gốc, chỉ đề xuất cho trường đang trống (ngày gia nhập,
  ngày sinh, chuyên ngành, kinh nghiệm, công tác tại, ngày bắt đầu công tác, SĐT); không bao giờ đề xuất họ tên,
  chức vụ, cấp bậc; trả độ tin cậy (khớp 3 lượt đọc / theo nhãn đúng định dạng / cần đối chiếu), phương pháp,
  văn bản bằng chứng, cảnh báo, mốc `updated_at`. Không ghi database.
- `PATCH /api/documents/{id}/supplements` (bắt buộc `expected_updated_at`): chỉ trường được chọn và còn trống.
  Hồ sơ chưa duyệt → ghi vào trường, đánh dấu chưa kiểm tra tới khi duyệt. Hồ sơ đã duyệt/SUCCESS/đã xuất →
  giữ ở trạng thái chờ trong evidence JSON, KHÔNG ghi vào trường nghiệp vụ nên không vào Excel/Copy/snapshot.
- `PATCH /api/documents/{id}/supplements/review`: xác nhận (ghi vào trường) hoặc bỏ từng bổ sung chờ;
  không đổi VERIFIED, cấp bậc, dấu EXPORTED. Sửa tay một trường thay thế bổ sung chờ của trường đó.
- Migration 12: bảng audit `document_field_events` (applied/pending/confirmed/discarded/superseded),
  khóa ngoại ON DELETE CASCADE để xóa vĩnh viễn vẫn chạy khi rollback về v0.6.9.
- Giao diện: nút "Đọc lại thông tin còn thiếu", bảng Trường | Giá trị hiện tại | OCR đề xuất | Độ tin cậy | Chọn
  áp dụng (không chọn sẵn); 409 giữ bảng để đối chiếu; khung "Bổ sung sau duyệt — Chưa kiểm tra".
- Test: `tests/test_supplements.py` (8), integration mới, frontend +4.

## 2026-12-12 — v0.6.9: Nhân viên mới — bỏ nhiễu cuối dòng, kinh nghiệm dạng câu, gợi ý tên gọi

- Đã triển khai riêng service app lên LAN (không migration), hậu kiểm chỉ đọc PASS, fingerprint trước = sau.
- Lỗi báo cáo (poster chữ thư pháp, tạo bằng v0.6.8): "Công tác tại" lẫn ký tự rác — cụm token trang trí
  ngoài cột chữ (khoảng cách bất thường, chiều cao lệch, độ tin cậy thấp) bị gộp vào cùng dòng OCR.
- `app/employee_profile.py` (`employee-profile-v3`):
  - Cắt cụm token cuối dòng chỉ khi tách bởi khoảng cách bất thường VÀ có ≥ 2 dấu hiệu nhiễu (độ tin cậy
    trung bình < 70, chiều cao lệch, không có từ ≥ 3 chữ cái). Trên 102 tài liệu chỉ cắt 2 dòng, đều là nhiễu.
  - Kinh nghiệm từ câu "… đã có N năm [M tháng] kinh nghiệm …" trong cột khung tiểu sử, khi không có nhãn
    "Kinh nghiệm:". Giữ đơn vị năm/tháng; không lấy số 4 chữ số, ngày, câu ngoài khung, "năm làm dự án".
    Chỉ tự chấp nhận khi câu có đủ "kinh nghiệm" và 3 lượt đọc độc lập cùng ra một số; ngược lại REVIEW.
    Không suy ra Chuyên ngành từ "lĩnh vực".
  - Ghi nhận tên gọi trong nội dung ("Anh <tên> đã có …") làm gợi ý cho người duyệt; không điền họ tên.
- Tên chữ thư pháp: 180 biến thể Tesseract trên 3 poster không cho họ tên đúng → không đổi thuật toán tên,
  vẫn REVIEW. Engine OCR offline khác (PyTorch) không đưa vào vì kích thước/RAM.
- `app/main.py`: `employee_information.name_mentions` trong chi tiết hồ sơ; `static/app.js`: gợi ý hiển thị khi
  họ tên cần đối chiếu.
- Test: `tests/test_employee_profile.py` (+4), `tests/frontend.test.cjs` (+2).

## 2026-12-12 — Sao lưu dự án lên Git (mã hóa) và tách mật khẩu khỏi file được commit

- Không triển khai, không đổi container/volume/database production. Hậu kiểm chỉ đọc PASS sau thay đổi.
- Git local (nhánh `main`): source, script, test, tài liệu, model OCR ở dạng rõ; dữ liệu nhân sự (dump PostgreSQL
  + ảnh gốc, `Data/`, bằng chứng QA và ground truth) chỉ ở dạng GnuPG AES-256 trong `backup/v0.6.8/` (file Git thường, mỗi file < 100 MB),
  kèm `MANIFEST.json`, `SHA256SUMS` và `docs/BACKUP_RESTORE.md`. Khóa giải mã ở ngoài repository.
- Mật khẩu database: `docker-compose.yml` bắt buộc `POSTGRES_PASSWORD` từ `.env` (không còn giá trị mặc định);
  `.env.example`, `README.md` dùng chỗ giữ chỗ; `app/db.py` bỏ mật khẩu khỏi chuỗi kết nối dự phòng.
  `.env` cục bộ (Git bỏ qua) giữ giá trị đang chạy; cấu hình compose đã giải biến giống hệt trước khi sửa.
- Bỏ dữ liệu nhân sự thật khỏi `tests/test_employee_profile.py`, `docs/EMPLOYEE_OCR_V042.md`;
  `scripts/verify_candidate_runtime.py` nạp giá trị kỳ vọng của poster từ nhãn riêng tư trong `.cache`.

## 2026-12-12 — v0.6.8: sửa trích "Công tác tại" nhiều dòng; chặn tự chấp nhận sai dấu

- Đã triển khai riêng service app lên LAN theo phê duyệt của người dùng (không migration), hậu kiểm chỉ đọc PASS.
- Audit 3 hồ sơ người dùng báo: 2 hồ sơ tạo bằng `employee-spatial-v3` (trước v0.6.6) có tiểu sử trống vì
  chưa từng được trích (thiếu dữ liệu lịch sử, không phải lỗi thuật toán hiện hành); 1 hồ sơ tạo bằng v0.6.7
  lộ lỗi thật: mảnh OCR nhiễu ngoài cột chữ được nối vào "Công tác tại", mất dòng thứ hai và "từ ngày".
- `app/employee_profile.py` (`employee-profile-v2`): dòng tiếp của "Công tác tại" phải cùng cột chữ với dòng
  nhãn (`_aligned`); mảnh ngoài cột bị bỏ qua thay vì cắt giá trị. Bản đọc lại theo dòng cắt "từ ngày" sau
  khi ghép dòng như bản đọc toàn trang.
- Luật chấp nhận trường chữ: phải khớp cả ba pipeline (toàn trang, dòng xám, mặt nạ nét trắng). Benchmark thấy
  toàn trang + dòng xám cùng mất một dấu và bị tự chấp nhận. Đổi lại: ít trường được tự chấp nhận hơn (đúng
  giá trị nhưng cần đối chiếu).
- Không đổi thuật toán đọc họ tên (biến thể crop rộng không ổn định trên tập cũ). Không migration.
- Test: `tests/test_employee_profile.py` (+3: mảnh ngoài cột, cắt "từ ngày" khi đọc lại, luật 3 pipeline).

## 2026-12-11 — v0.6.7: Sheet Nhân viên mới 11 cột; snapshot Excel bất biến cho lịch sử xuất

- Đã triển khai riêng service app lên LAN; migration 11 chạy khi khởi động; hậu kiểm chỉ đọc PASS.
- Người dùng duyệt mở rộng sheet "Nhân viên mới" 5 → 11 cột: giữ STT | HỌ TÊN | CHỨC VỤ |
  NGÀY GIA NHẬP | CẤP BẬC, thêm NGÀY SINH | CHUYÊN NGÀNH | KINH NGHIỆM | CÔNG TÁC TẠI |
  NGÀY BẮT ĐẦU CÔNG TÁC | SỐ ĐIỆN THOẠI. Excel 8/9/11/9. Ngày là ngày Excel (dd/mm/yyyy),
  SĐT là text; ngày gia nhập và ngày bắt đầu công tác độc lập, không điền thay nhau; trường
  trống để trống. Copy dòng/Copy toàn bộ/bảng lịch sử dùng cùng 11 cột (`recordRow`).
- Audit "Tải lại" lịch sử xuất: trước v0.6.7 endpoint dựng lại workbook theo dữ liệu và
  định dạng hiện tại, không giữ tệp đã xuất.
- Migration 11 (`document_export_batches`): `workbook` BYTEA, `workbook_sha256`,
  `workbook_format`, `workbook_purged_at`, `workbook_purge_reason`; trigger
  `ocr_export_snapshot_immutable` chặn thay snapshot và chặn gắn snapshot sau khi tạo.
  "Xuất hồ sơ mới" lưu đúng bytes đã gửi trong cùng transaction với dấu đã xuất.
- `GET /api/exports/{id}.xlsx`: có snapshot → trả nguyên bytes (kiểm SHA-256, header
  `X-OCR-Export-Snapshot: ORIGINAL`); không có → bản tái tạo, tên tệp `_TAI_TAO_du_lieu_hien_tai`,
  header `RECONSTRUCTED_NOT_STORED`/`RECONSTRUCTED_PURGED`. `GET /api/exports` thêm `snapshot`,
  `records_missing`, `records_edited_since`. UI ghi rõ "Tải lại bản gốc" / "Tải bản tái tạo".
- Xóa vĩnh viễn hồ sơ thuộc một lần xuất có snapshot → gỡ snapshot (không sửa), giữ dòng
  lần xuất và số lượng, đúng cam kết "xóa dữ liệu liên quan".
- Lần xuất cũ (1 lần, 49 hồ sơ, xuất dưới v0.6.2 với layout 8/7/5/9) không có tệp gốc;
  không tuyên bố khôi phục chính xác; không backfill snapshot.
- Script: `check_deployment.py` (11 cột khi live ≥ 0.6.7, kiểm migration 11/trigger/checksum),
  `verify_postgres17_backup.py` (migration 11), `run_grade_browser.py`,
  `verify_candidate_runtime.py`, `verify_grade_browser.cjs` (8/9/11/9, 14 cột bảng lịch sử).
- Test: Excel 11 cột (unit + integration), snapshot/trigger/purge/reconstruction integration,
  frontend TSV 11 cột và nhãn lịch sử xuất.

## 2026-12-11 — v0.6.6: Nhân viên mới — trích tiểu sử trên poster chào mừng

- Đã triển khai riêng service app lên LAN; migration 10 chạy khi khởi động; hậu kiểm chỉ đọc PASS.
- Root cause: extractor cũ cố ý chỉ lấy 3 trường (họ tên, chức vụ, ngày gia nhập); dòng
  OCR toàn trang hay rơi dấu tiếng Việt ở phần tiểu sử; chữ thư pháp (layout B) Tesseract
  không đọc được.
- `app/employee_profile.py` (mới, `employee-profile-v1`): đọc theo nhãn trên các dòng
  không gian của OCR toàn trang — Ngày sinh/Sinh ngày, Chuyên ngành, Kinh nghiệm…,
  Công tác tại (nối dòng tiếp sát bên dưới), "từ ngày" ngay sau nơi công tác →
  `ngay_bat_dau_cong_tac` (không bao giờ là ngày gia nhập), Thông tin liên hệ/Số điện
  thoại → chuỗi số, giữ số 0 đầu. Không dùng tọa độ cố định, tên file hay từ điển.
- Trường chữ được đọc lại trên crop dòng (xám, psm 7, ≤ 8 lượt / 8 s): chỉ nhận tự
  động khi bản đọc toàn trang và bản đọc dòng giống hệt; khác nhau → giữ đoán theo đa
  số từ và đặt REVIEW cho trường đó (đã thấy hai pipeline cùng đọc sai một dấu).
  Ngày sai/không hợp lý, SĐT sai dạng, nhãn lặp mâu thuẫn → để trống + REVIEW.
- Lưu: migration 10 thêm cột nullable `ngay_sinh`, `chuyen_nganh`, `kinh_nghiem`,
  `ngay_bat_dau_cong_tac`; nơi công tác dùng `cong_trinh_hien_tai`, SĐT dùng
  `so_dien_thoai`. Không backfill, không OCR lại hồ sơ cũ.
- API/PATCH: Nhân viên mới nhận 6 trường mới (tùy chọn); điều kiện VERIFIED vẫn là 3
  trường lõi + cấp bậc đã xác nhận (`EMPLOYEE_REQUIRED`). Quy tắc đề xuất cấp bậc
  theo chức vụ không đổi. Phiên bản ảnh `employee-spatial-v4`.
- Form Nhân viên mới: thêm NGÀY SINH, CHUYÊN NGÀNH, KINH NGHIỆM, SỐ ĐIỆN THOẠI, CÔNG TÁC
  TẠI, NGÀY BẮT ĐẦU CÔNG TÁC; trường chưa chắc được tô và liệt kê "Cần đối chiếu ảnh".
- Excel sheet "Nhân viên mới" giữ 5 cột (chưa có quyết định nghiệp vụ); Copy TSV 5 cột.
- Tên: không đổi logic (thử nghiệm biến thể không ổn định); vẫn REVIEW khi các lượt
  đọc mâu thuẫn. Chữ thư pháp vẫn chưa đọc được → REVIEW, người dùng nhập.
- Test mới `tests/test_employee_profile.py` (13), integration lưu/sửa/không xuất tiểu sử,
  migration 10 không backfill; cập nhật các test hợp đồng cũ "nhân viên mới chỉ 3 trường /
  không lưu ngày sinh / ẩn SĐT"; `verify_postgres17_backup.py` kiểm migration 10.

## 2026-12-11 — v0.6.5: Sheet Điều chuyển 9 cột (người dùng duyệt)

- Đã triển khai riêng service app lên LAN (không migration), hậu kiểm chỉ đọc PASS.
- `app/excel.py`: sheet "Điều chuyển" = STT | HỌ TÊN | CHỨC VỤ HIỆN TẠI | CÔNG TRÌNH
  HIỆN TẠI | CHỨC VỤ SAU ĐIỀU CHUYỂN | CÔNG TRÌNH SAU ĐIỀU CHUYỂN | NGÀY ĐIỀU CHUYỂN |
  SỐ ĐIỆN THOẠI | EMAIL (`TRANSFER_HEADERS`/`TRANSFER_KEYS`). Ngày vẫn là ngày Excel,
  số điện thoại vẫn là text. `HEADERS`/`KEYS` 7 cột giữ cho helper cũ `build_xlsx`.
- Frontend: bảng lịch sử tab Điều chuyển, Copy dòng/Copy toàn bộ TSV theo đúng 9 cột.
- `scripts/check_deployment.py` kiểm 9 cột khi live ≥ 0.6.5, 7 cột với bản cũ;
  `verify_candidate_runtime.py`/`run_grade_browser.py` cập nhật 8/9/5/9.
- Tải lại một lần xuất trong lịch sử sinh file theo định dạng hiện tại (9 cột) — hành vi
  tải lại vốn dùng giá trị hiện tại của hồ sơ; dấu đã xuất không đổi.
- Hồ sơ Điều chuyển OCR trước v0.6.4 có cột Chức vụ hiện tại/Email trống (không tự
  OCR lại).

## 2026-12-11 — v0.6.4: Trích xuất Điều 1 Quyết định Điều chuyển đầy đủ hơn

- Đã triển khai riêng service app lên LAN (không migration), hậu kiểm chỉ đọc PASS.
- Root cause: OCR engine đọc đủ chữ; parser chỉ nhận công trình đích khi ngay sau
  "tại" là "công trình"/"dự án" → bỏ sót "tại Cụm công trình …" (chức vụ mới và
  công trình đích rỗng, REVIEW). Phân loại đã đúng.
- `app/parser.py`: tách "<chức vụ> tại [công trình|dự án] <nơi>" ở từ "tại" thật
  (không cắt ở "tài/tái/tải"); nơi đích không bắt buộc "công trình"; giữ nguyên dạng
  cũ khi có tiền tố "công trình". Thêm `chuc_vu_cu` (chức vụ hiện tại, sau ", là") và
  `email` (dòng "Email:" trong Điều 1, giữ nguyên như OCR đọc, sai định dạng → cảnh
  báo REVIEW). Hai trường mới tùy chọn, không làm hồ sơ thành REVIEW khi vắng.
  Phiên bản trích xuất `article1-transfer-v2`.
- Lưu vào cột có sẵn `chuc_vu_cu`, `email`; PATCH Điều chuyển nhận hai trường này;
  điều kiện SUCCESS/VERIFIED giữ 5 trường bắt buộc như trước.
- Form Điều chuyển: nhãn "CHỨC VỤ SAU ĐIỀU CHUYỂN", thêm "CHỨC VỤ HIỆN TẠI", "EMAIL".
  Excel sheet Điều chuyển và dòng Copy TSV giữ 7 cột; đề xuất 9 cột chờ phê duyệt.
- Hồ sơ cũ không tự OCR lại; trường mới của hồ sơ cũ để trống.
- Test: `tests/test_transfer_article1.py` (9 case); cập nhật test hợp đồng cũ
  "Điều chuyển không có email" trong phone/integration/frontend tests.

## 2026-12-11 — v0.6.3: Tự lưu kết quả OCR, tách Lưu thay đổi khỏi Xác nhận duyệt

- Đã triển khai riêng service app lên LAN (không migration), hậu kiểm chỉ đọc PASS.
- Audit: backend đã tự lưu mỗi ảnh ngay sau OCR (kể cả REVIEW/UNKNOWN), batch không
  chờ duyệt, refresh phục hồi được. Không viết lại phần lưu.
- `PATCH /api/documents/{id}`: `verify` (mặc định true để tương thích; false = chỉ
  lưu thay đổi, không bao giờ chuyển VERIFIED, giữ SUCCESS/VERIFIED nếu vẫn đủ trường)
  và `expected_updated_at` (khác phiên bản → 409, không ghi đè). Hồ sơ trả thêm
  `updated_at`, `ocr_failed`.
- OCR engine lỗi: ảnh và hồ sơ REVIEW vẫn được lưu, `ocr_json.ocr_failed` + cảnh báo;
  tải lại đúng ảnh → OCR lại trên cùng hồ sơ (`trigger = ocr_retry_after_failure`).
- Frontend: badge "Đã lưu tự động" tách khỏi trạng thái duyệt; "Lưu thay đổi" chỉ bật
  khi form khác dữ liệu đã lưu; nút riêng "Xác nhận đã duyệt"/"Lưu & xác nhận";
  "Xác nhận & mở hồ sơ tiếp"; thông báo batch/upload theo 4 câu của người dùng; nút
  "Thử lại OCR". Khi 409: tải bản mới nhất nhưng giữ bản nháp người dùng (chưa lưu).
- Hồ sơ UNKNOWN vẫn chỉ giữ ảnh gốc, không lưu văn bản OCR (thiết kế sẵn có).

## 2026-12-11 — v0.6.2: Xuất Excel hồ sơ mới

- Đã triển khai lên LAN (migration 9 khi khởi động), hậu kiểm chỉ đọc PASS.

- Người dùng muốn "xóa hết để lần sau chỉ xuất những cái mới"; người dùng chọn
  phương án **đánh dấu đã xuất** (không xóa dữ liệu).
- Nút "↓ Xuất hồ sơ mới (N)" → `POST /api/exports` (cần header xác nhận cùng nguồn):
  chỉ hồ sơ đủ điều kiện xuất và chưa từng xuất; tạo workbook rồi đánh dấu
  `exported_at`/`export_batch_id` trong cùng transaction, khóa dòng (2 lần bấm
  không xuất trùng), không đổi `updated_at`. Không còn hồ sơ mới → 409.
- "↓ Xuất toàn bộ" (`GET /api/export.xlsx`) giữ nguyên. Tóm tắt xuất thêm `new`.
- Lịch sử xuất: `GET /api/exports`, tải lại một lần xuất
  `GET /api/exports/{id}.xlsx` (giá trị hiện tại của hồ sơ). Bảng hiển thị
  "Đã xuất dd/mm/yyyy".
- Migration 9 (expand-only): `documents.exported_at`, `documents.export_batch_id`,
  bảng `document_export_batches`. Sửa hồ sơ sau khi xuất không làm nó "mới" lại.

## 2026-12-11 — v0.6.1: Kiêm nhiệm — tải lại ảnh cũ, Email, bằng chứng phân loại

- Đã triển khai lên LAN (app-only, migration 8 tự chạy khi khởi động), hậu kiểm
  chỉ đọc PASS.
- Root cause người dùng "chưa OCR được": 7 lần tải lên sau v0.6.0 đều trùng SHA-256
  với 5 hồ sơ UNKNOWN lưu từ v0.5.9; chống trùng trả lại hồ sơ cũ, không OCR lại,
  nên classifier Kiêm nhiệm chưa từng chạy trên các ảnh đó.
- Tải lại đúng ảnh gốc của hồ sơ nháp UNKNOWN do classifier phiên bản cũ phân loại
  → OCR lại và phân loại lại chính hồ sơ đó (giữ ID/SHA/ảnh/ngày tạo, REVIEW,
  `classification_json.trigger = duplicate_upload_reclassification`). Không áp
  dụng cho hồ sơ đã có loại, đã thu hồi, đã lưu (VERIFIED) hoặc vừa được classifier
  hiện tại xét (retry sau mất phản hồi vẫn không OCR lại). Vẫn UNKNOWN → không đổi gì.
- Classifier `anchors-v5`: tiêu đề "về việc kiêm nhiệm"/"kiêm nhiệm công tác" là
  bằng chứng chính (chịu ngắt dòng, dính chữ, dấu câu, mất dấu); "nay kiêm" ở Điều 1
  bổ sung; thiếu "nay kiêm" → vẫn Kiêm nhiệm + cảnh báo; chỉ "nay kiêm" → UNKNOWN.
  "kiểm tra" không bị nhận nhầm. UI hiển thị bằng chứng phân loại.
- Trường Email (migration 8: `email VARCHAR(254)` nullable, không backfill): đọc từ
  dòng "Email:" trong Điều 1, kiểm cú pháp, không sửa; không có thì để trống.
  API/form/TSV/Excel; Email chỉ được phép ở trường email (các trường khác vẫn chặn
  "@"; raw/article text vẫn ẩn email). Sheet Kiêm nhiệm 9 cột (thêm EMAIL); 3 sheet
  cũ giữ 8/7/5.
- Tên công trình viết khác ở phần sau văn bản → cảnh báo kèm cách viết khác, không
  tự ghi đè (đo: bản lặp đúng 1 lần, sai 1 lần). `ocr_json.field_review` đánh dấu
  hai trường công trình (và SĐT/Email khi có cảnh báo) để form tô "cần đối chiếu".
- Scripts: `check_deployment.py` (8 hay 9 cột theo version, migration 8),
  `verify_postgres17_backup.py` (migration 8 không backfill), browser acceptance
  kiểm Email và bằng chứng phân loại.

## 2026-12-10 — v0.6.0: loại tài liệu Kiêm nhiệm

- Đã triển khai lên LAN (app-only, migration 7 tự chạy khi khởi động), hậu kiểm
  chỉ đọc PASS. Thiết kế và số đo: `docs/KIEM_NHIEM_DESIGN.md`.
- Loại `CONCURRENT_APPOINTMENT_DECISION` ("Kiêm nhiệm"): classifier cần tiêu đề
  "về việc kiêm nhiệm" và Điều 1 "nay kiêm" (bỏ qua "nay kiểm tra"); extractor
  `app/concurrent_extractor.py` lấy họ tên, chức vụ hiện tại, công trình hiện
  tại, chức vụ kiêm nhiệm, công trình kiêm nhiệm, ngày hiệu lực, SĐT chỉ từ
  Điều 1; luôn REVIEW; tái dùng kiểm tra nhất quán họ tên v0.5.9.
- Migration 7 (expand-only): `chuc_vu_kiem_nhiem VARCHAR(250)`,
  `cong_trinh_kiem_nhiem TEXT`, nullable, không backfill, không phân loại lại.
- API: type mới ở danh sách/lọc/xóa lô/xác nhận loại thủ công, PATCH 2 trường
  mới, điều kiện xuất, bộ lọc cần duyệt, thống kê (`appointment`, `concurrent`),
  tìm kiếm không dấu cả công trình kiêm nhiệm.
- Excel thêm sheet thứ 4 "Kiêm nhiệm" (8 cột) ở cuối; 3 sheet cũ giữ 8/7/5.
- Frontend: tab Kiêm nhiệm sau Bổ nhiệm, form "Thông tin kiêm nhiệm" (CHỨC VỤ
  HIỆN TẠI / CHỨC VỤ KIÊM NHIỆM / CÔNG TRÌNH KIÊM NHIỆM), giới thiệu 4 loại,
  lựa chọn xác nhận loại thủ công, TSV 8 cột.
- Scripts: `check_deployment.py` (3 hay 4 sheet theo version, migration 7),
  `verify_postgres17_backup.py` (migration 7 không backfill),
  `run_grade_browser.py`/`verify_grade_browser.cjs` (batch hỗn hợp 4 loại, duyệt
  và xuất Kiêm nhiệm), `verify_candidate_runtime.py` (4 sheet).
- Tests: `tests/test_concurrent.py`, integration end-to-end PostgreSQL, 3 test
  frontend mới; các test 3 sheet/6 migration cập nhật.

## 2026-12-10 — v0.5.9: kiểm tra nhất quán họ tên Điều 1 (Bổ nhiệm)

- Đã triển khai riêng service app lên LAN, hậu kiểm chỉ đọc PASS.
- Lỗi báo cáo: một Quyết định Bổ nhiệm lưu họ tên sai dấu thanh ở âm tiết cuối
  (thêm dấu hỏi). Nguyên nhân: Tesseract đọc sai dấu ở đúng lần xuất hiện trong
  Điều 1; 4 lần xuất hiện khác trong cùng văn bản đọc đúng; parser chọn đúng
  vị trí Điều 1; giá trị chưa từng bị sửa (0 audit, `updated_at` = `created_at`).
- `app/appointment_name_check.py`: khi cách viết tên ở Điều 1 là thiểu số so với
  đa số tuyệt đối các lần xuất hiện khác (so khớp bỏ dấu để định vị, so sánh có
  dấu), OCR lại vùng dòng tên Điều 1 trên ảnh gốc bằng 3 biến thể nhẹ cố định
  (màu/xám, `vie`, PSM 6/7, không threshold). Chỉ đổi giá trị khi cả 3 lần đọc
  lại thống nhất và trùng đa số văn bản; luôn REVIEW kèm cảnh báo khi kích hoạt.
  Không đổi chữ cái gốc, không từ điển, không hardcode. Bằng chứng lưu ở
  `ocr_json.name_check`. Không kích hoạt → hành vi v0.5.8, không OCR thêm.
- Test: `tests/test_appointment_name_check.py` (11, tên tổng hợp).

## 2026-12-10 — v0.5.8: Ngày ký không còn bắt buộc

- Đã triển khai riêng service app lên LAN, hậu kiểm chỉ đọc PASS.

- Theo yêu cầu người dùng: ô Ngày ký bị bỏ khỏi form Bổ nhiệm; Ngày hiệu lực
  là ngày chính. `REQUIRED` của Bổ nhiệm còn `ho_ten`, `chuc_vu_moi`,
  `cap_bac`, `ngay_hieu_luc` → áp dụng cho trạng thái OCR, lưu (VERIFIED),
  luật xuất Excel, bộ lọc "cần duyệt" và hậu kiểm `check_deployment.py`
  (chặn theo version: bản < 0.5.8 vẫn yêu cầu ngày ký).
- Ngày ký in đọc chắc vẫn được lưu; chữ số viết tay không đọc/không đoán. Form
  không gửi `ngay_ky` khi lưu nên không xóa giá trị OCR đã đọc. API PATCH vẫn
  nhận `ngay_ky` (tương thích).
- Excel giữ 8 cột: NGÀY KÝ = ngày ký nếu có, không thì Ngày hiệu lực. Chỉ lúc
  xuất file (và dòng copy TSV), không ghi ngược vào DB.
- Khung ảnh dòng ngày ký giữ lại để tham khảo, hiện "Ngày ký OCR đã đọc: …"
  hoặc "Chưa đọc được ngày ký — cột NGÀY KÝ trong Excel dùng Ngày hiệu lực".
- Hồ sơ cũ: cảnh báo "Chưa đọc chắc ngày ký…" đã lưu được ẩn khi hiển thị;
  trạng thái REVIEW đã lưu giữ nguyên tới khi người duyệt bấm Lưu (không tự
  nâng trạng thái, không backfill).
- Test/nghiệm thu cập nhật: unit, integration (luật xuất, cảnh báo cũ, lưu
  không ngày ký → Excel dùng Ngày hiệu lực), frontend 73, `verify_candidate_runtime.py`,
  `verify_grade_browser.cjs`, `run_grade_browser.py`.

## 2026-12-10 — v0.5.7: khung đối chiếu Ngày ký (Bổ nhiệm)

- Đã triển khai riêng service app lên LAN, hậu kiểm chỉ đọc PASS.

- Form Bổ nhiệm có khung "Đối chiếu ngày ký trên ảnh gốc" ngay sau trường Ngày ký:
  hiển thị chính ảnh gốc đang lưu (`/api/documents/{id}/image`, không tạo bản
  sao), khớp vào dòng in ", ngày … tháng … năm YYYY" ở đầu trang. Phóng to/thu
  nhỏ (nút, con lăn, phím +/−), kéo hoặc phím mũi tên, "Về dòng ngày ký" (0),
  "Toàn ảnh", "Mở ảnh gốc". Không định vị chắc → toàn ảnh + cảnh báo, nút
  "Về dòng ngày ký" bị khóa; hộp đo trên ảnh khác kích thước cũng bị từ chối.
- `app/appointment_extractor.signing_region()` (thuần, không DB) định vị dòng
  chỉ từ từ OCR đã có, yêu cầu đúng một dòng trong phần đầu trang trước tiêu đề
  QUYẾT ĐỊNH. Không đọc chữ số viết tay, không đổi trường/cảnh báo/trạng thái;
  Ngày ký vẫn trống + REVIEW, Ngày hiệu lực độc lập.
- `ocr_json.signing_region` (JSONB sẵn có, không migration) lưu toạ độ cho hồ
  sơ Bổ nhiệm mới. `GET /api/documents/{id}/signing-region` trả `stored`; hồ
  sơ cũ được OCR lại chỉ-đọc ảnh đang lưu, cache trong RAM tiến trình (64 mục),
  không ghi DB; OCR bận > 2 s → `busy`, UI dùng toàn ảnh.
- Test: `tests/test_signing_region.py` (9), integration endpoint
  stored/legacy/404/không ghi DB, frontend 4 test khung + 1 test race cấp bậc.
- Nghiệm thu `scripts/verify_grade_browser.cjs`/`run_grade_browser.py`: kiểm
  khung + nhập/lưu Ngày ký cho 2 ảnh có nhãn, kiểm hồ sơ cũ; sửa điều kiện chờ
  sai gây timeout chập chờn ở bước xác nhận cấp bậc NV mới; thêm chẩn đoán
  (API method/path/status, console, trạng thái UI) vào báo cáo private.

## 2026-12-09 — v0.5.6, giai đoạn 2: luồng duyệt hồ sơ

- Đã triển khai riêng service app lên LAN, nghiệm thu chỉ đọc PASS.

- `GET /api/documents` nhận thêm `review=true` để chỉ lấy hồ sơ active chưa đủ
  điều kiện xuất. Response có thêm `pending_counts` theo loại và
  `pending_total`. Điều kiện SQL `export_ready_condition()` dùng cùng quy tắc
  với `app/excel.py` và null-safe, kiểm bằng test integration.
- UI lịch sử: badge số hồ sơ cần duyệt trên từng tab loại và ô "Chỉ hồ sơ
  cần duyệt".
- UI bước 03: thanh "Cần duyệt k/N" có ← Trước / Tiếp → và nút "Lưu & mở hồ
  sơ tiếp". Phím tắt Ctrl+Enter để lưu, Alt+←/→ để chuyển hồ sơ (chỉ khi có
  hồ sơ để chuyển, nên phím Back/Forward của trình duyệt vẫn dùng được ở chỗ
  khác). Có hỏi lại khi còn thay đổi chưa lưu.
- Đánh dấu trường: bắt buộc còn trống viền đỏ, OCR chưa chắc
  (`field_review` của Nhân viên mới) viền vàng. Viền đỏ tự bỏ khi nhập.
- Chưa tách `static/app.js` thành module. Việc này đụng cache-busting,
  server test và script nghiệm thu, giá trị với người dùng thấp nên để sau.

## 2026-12-09 — v0.5.5, giai đoạn 3: backend nhẹ và ổn định hơn

- Đã triển khai riêng service app lên LAN, nghiệm thu chỉ đọc PASS.

- `app/ocr.py`: cache danh sách ngôn ngữ Tesseract 5 phút. Trước đây mỗi lượt
  OCR spawn thêm `tesseract --list-langs` (~38 ms trên host). Lỗi không bị cache.
- `app/main.py`: request OCR chờ lượt tối đa `OCR_QUEUE_WAIT_SECONDS` (45 s)
  thay vì 503 sau 3 s. Hàng chờ giới hạn `OCR_MAX_WAITING` (8). Biên nhận
  upload có trạng thái `QUEUED`, UI hiện "Đang chờ lượt OCR trên máy chủ".
- `/api/documents`, tóm tắt và file Excel dùng bản ghi rút gọn. Ba nơi này
  bỏ `raw_text`, `article1_text`, `employee_information`, `processing_metrics`
  và defer cột text khi query. Chi tiết vẫn lấy đủ qua `/api/documents/{id}`.
  Trên dữ liệu LAN, 43 dòng giảm từ 145 KB xuống 71 KB (~51%).
- Tìm kiếm không phân biệt dấu ("nguyen van" khớp "Nguyễn Văn"). Dùng
  `translate()` sẵn có của PostgreSQL và `app/search.py`, không cần
  extension hay migration.

## 2026-12-09 — Công cụ kiểm thử: tự dọn network Docker tạm

- `scripts/verify_postgres17_backup.py` và `scripts/run_grade_browser.py` xóa
  network riêng của lượt chạy trong `finally`, ghi `private_network_removed`.
  Container probe vẫn được giữ ở trạng thái dừng để audit.
- Thêm `scripts/cleanup_private_networks.py`. Mặc định chỉ liệt kê;
  `--apply` chỉ xóa network khớp đúng mẫu probe và không có container nào gắn vào.
- Không đổi app/image production.

## 2026-12-09 — v0.5.4, xuất Excel rõ ràng và xác nhận cấp bậc hàng loạt

- Đã triển khai riêng service app lên LAN và nghiệm thu chỉ đọc.
  `scripts/verify_candidate_runtime.py` kiểm thêm sheet được mở mặc định.

- Workbook mở vào sheet đầu tiên có dữ liệu (`activeTab`, `tabSelected`).
  Giữ đúng 3 sheet, thứ tự và số cột 8/7/5.
- `app/excel.py`: `export_exclusion`/`export_summary` là nguồn quy tắc
  duy nhất cho workbook và tóm tắt. Tập hồ sơ được xuất không đổi.
- API mới `GET /api/export/summary` trả số dòng xuất và lý do bị loại
  theo loại tài liệu.
- API mới `POST /api/employee-grade/confirm-batch` (header
  `X-OCR-Action: confirm`, tối đa 100) chỉ xác nhận đề xuất cấp bậc hiện
  hành của Nhân viên mới đã đủ họ tên, chức vụ, ngày gia nhập. Mỗi hồ sơ
  một transaction, ghi `DocumentGradeEvent`. Không có migration.
- Giao diện: dòng tóm tắt trên bảng, nút Xuất tải bằng fetch, có trạng
  thái và báo lỗi. Có hộp thoại Xác nhận cấp bậc chọn từng dòng và xem ảnh gốc.

## 2026-11-30 — v0.5.3, Ctrl+V thêm ảnh vào hàng đợi OCR

- Lần dán ảnh đầu tiên tạo hàng đợi. Các lần dán tiếp theo nối ảnh vào
  danh sách đang chờ. Giữ thao tác dán văn bản ở trường nhập và hộp thoại.
- Đọc FileList từ sự kiện paste, kiểm tra định dạng, dung lượng và số
  pixel, bỏ qua ảnh trùng byte và từ chối lượt dán vượt 20 ảnh.
- Bổ sung kiểm thử nhiều lần dán, dán nhiều tệp, đổi nguồn giữa picker,
  clipboard và kéo thả, cùng một lần bấm OCR toàn bộ lô trên Docker test.
- Triển khai riêng service app và nghiệm thu Ctrl+V từ clipboard Windows
  trên Edge và Chrome qua IP LAN. Hậu kiểm giữ đủ 35 hồ sơ, 36 tệp và audit.

## 2026-11-30 — v0.5.2, thêm ảnh từ nhiều lần chọn

- Đưa nút chọn tệp ra khỏi khối bị ẩn khi chuyển sang xem trước. Nút chuyển
  thành **Thêm ảnh** khi đã có ảnh và đưa ảnh đang xem vào hàng đợi khi
  bổ sung tệp. Nút **Đổi ảnh** tiếp tục phục vụ thao tác thay một ảnh.
- Hiển thị dung lượng từng tệp, cho bỏ ảnh đang xem và đưa nút nhận diện
  cùng tiến độ lên trên hàng đợi. Một lần chọn vượt giới hạn 20 ảnh được
  từ chối nguyên lượt chọn đó, giữ các ảnh đã có.
- Mở rộng kiểm thử trình duyệt qua nút chọn tệp thật, thêm từng lượt, và
  đối chiếu số request, hồ sơ PostgreSQL và ảnh sau OCR trong Docker riêng.
- Triển khai riêng service app sau khi xác minh backup, restore, rollback
  và READY. Hậu kiểm LAN xác nhận giữ 35 hồ sơ, 36 tệp và lịch sử audit.

## 2026-11-30 — v0.5.1, Bổ nhiệm và hàng đợi OCR

- Bỏ số quyết định khỏi OCR, form, API nghiệp vụ, tìm kiếm, TSV và Excel
  Bổ nhiệm. Giữ cột nullable và giá trị lịch sử, giữ nguyên schema 6. Ba sheet
  dùng 8/7/5 cột. Ngày ký viết tay chưa rõ vẫn REVIEW và được lưu nháp.
- Hàng đợi hiện có hiển thị nút Nhận diện tất cả kèm số ảnh, cho bỏ ảnh
  chờ, xem thumbnail và tổng hợp theo trạng thái, thử lại từng ảnh lỗi.
  Từng ảnh vẫn đi qua API upload tuần tự và khóa SHA-256 hiện có.
- IndexedDB lưu từng mục để khôi phục khi tải lại cùng tab. Tệp đã lưu
  được giải phóng khỏi hàng đợi cục bộ. Ảnh chờ/thất bại và thumbnail có
  hạn 24 giờ. Bắt đầu lượt mới dọn ngay danh sách cục bộ.
- Biên nhận ngắn hạn phân biệt đã upload, đang OCR và đã lưu trên server.
  Sau mất phản hồi hoặc restart, đối chiếu lại hồ sơ đã lưu theo SHA-256
  bằng truy vấn đọc. Kết quả OCR và audit cũ không bị viết lại.
- Triển khai image đã kiểm thử sau backup mới, restore, rollback và READY.
  Nghiệm thu chỉ đọc xác nhận giữ 34 hồ sơ, 35 file và audit trên PostgreSQL 17.12.

## 2026-11-30 — Triển khai v0.5.0 Docker LAN

- Đưa image đã kiểm thử lên service app. Startup thực hiện migration 6
  trong khi giữ PostgreSQL container/volume và ảnh gốc. Guard READY mới
  đối chiếu backup 32 hồ sơ và 33 file trước rollout.
- Nghiệm thu sau rollout khớp hồ sơ, ảnh và audit. Excel có ba sheet
  9/7/5 cột. Edge/Chrome kiểm tra trên asset live bằng các yêu cầu chỉ đọc
  và API giả lập được chặn tại trình duyệt. Batch OCR thật và lưu/chỉnh sửa
  kiểm chứng trong stack cô lập.

## 2026-11-30 — Đối chiếu ground truth Bổ nhiệm v0.5.0

- Đối chiếu tên ở tiêu đề và các điều trên ảnh gốc. Ghi lý do hiệu chỉnh
  bản chép trong fixture riêng gắn SHA-256, tách khỏi tên nhân sự chính thức
  và giá trị người dùng xác nhận sửa.
- Tách nhãn hai ảnh thật khỏi script nghiệm thu. Docker API và bài batch
  Edge/Chrome dùng chung nhãn đã duyệt, kiểm tra đúng byte ảnh trước khi
  so khớp kết quả. Khâu xác nhận header giữ nguyên tên do OCR đọc đúng.
- OCR riêng từng ô viết tay trên hai ảnh. Các kết quả chưa đủ nhất quán,
  giữ REVIEW cho số quyết định và ngày ký. Runtime v0.5.0 giữ nguyên image
  đã kiểm thử. Không rollout production.

## 2026-11-30 — v0.5.0 candidate, Bổ nhiệm và tải nhiều ảnh

- Kích hoạt loại `APPOINTMENT_DECISION`, dùng lại tab, bộ lọc, phân trang
  và lifecycle hiện có. Trích chức vụ cũ/mới, cấp bậc, ngày hiệu lực và SĐT
  từ Điều 1. Số quyết định và ngày ký lấy từ đầu văn bản; trường viết tay
  chưa đủ bằng chứng được đưa vào REVIEW để đối chiếu ảnh gốc.
- Migration 6 thêm năm cột nullable, gồm hai cột DATE. Lưu Bổ nhiệm và xuất
  sheet có sẵn với 9 cột. Điều chuyển giữ 7 cột, Nhân viên mới giữ 5 cột.
- Chọn, thả và dán nhiều ảnh theo quy trình hiện có. Tối đa 20 ảnh, từng
  tệp có trạng thái và liên kết mở hồ sơ. Mỗi trình duyệt upload tuần tự;
  server giữ tối đa hai ảnh đang giải mã/OCR mỗi tiến trình. Lỗi từng tệp
  được cô lập. Ảnh trùng SHA-256 trả hồ sơ cũ.
- Đã xác minh 399 pytest, restore và migration trên PostgreSQL 17.12 riêng.
  Test API Docker đọc hai ảnh thật và lưu đối chiếu trước khi xuất Excel.
  Production tiếp tục chạy v0.4.5.

## 2026-11-30 — v0.4.5, OCR Nhân viên mới và cấp bậc

- Xác minh viền nhạt có đủ bốn cạnh và nhãn. Giới hạn ứng viên OCR theo crop,
  bảo toàn phần chữ hợp lệ sát đệm trắng và ghi metadata bằng chứng theo trường.
- Bổ sung anchor chức vụ dựa trên hình học heading/tiểu sử cho poster chữ
  nghệ thuật, yêu cầu hai lượt crop cùng cho kết quả đáng tin cậy.
- Đề xuất cấp bậc khi chức vụ đang REVIEW và khớp mapping. Form tự chọn cấp
  đề xuất, thông báo cần xác nhận và giữ cấp đã xác nhận/chỉnh thủ công. Hồ sơ
  cũ nhận gợi ý khi đọc qua API. Excel tiếp tục chỉ nhận cấp đã xác nhận.
- Benchmark Linux 9 poster thật, mẫu đối chứng Điều 1, 389 pytest trên
  PostgreSQL 17.12 và 59 bài mỗi trình duyệt Edge/Chrome. Triển khai riêng app
  sau khi restore, rollback và READY đạt. Nghiệm thu LAN chỉ đọc xác nhận
  29 hồ sơ, 30 file và các biên nhận xóa khớp snapshot.

## 2026-11-28 — v0.4.4, chọn nhiều và xóa hẳn theo lô

- Thêm checkbox từng hồ sơ và chọn toàn bộ trang, trạng thái chọn một
  phần, chọn khớp bộ lọc có xác nhận phạm vi từ backend.
- Thêm preview, commit và tra cứu biên nhận lô. Migration 5 thêm bảng
  chốt phạm vi. Cùng logic xóa từng hồ sơ để khóa theo UUID và dọn ảnh
  có thể retry. Giới hạn 100 hồ sơ, phiên xác nhận 10 phút.
- Đã chạy 376 pytest, 58 bài Edge và 58 bài Chrome thành công. Đã kiểm
  thử restore/rollback và xóa hồ sơ giả lập qua app Docker riêng. Rollout
  LAN ban đầu bị auto-review từ chối. Sau khi có phê duyệt, guard độ mới
  của backup dừng lần rollout đó vì hai lần thu hồi sau snapshot.
- Tạo snapshot mới, restore và kiểm chứng rollback trên PostgreSQL 17
  riêng. READY PASS. Đã triển khai app v0.4.4 và migration 5. Nghiệm
  thu Edge/Chrome qua LAN và xác nhận giữ 27 hồ sơ, hai sự kiện thu hồi,
  26 biên nhận xóa và 28 file. Mọi thử nghiệm xóa chạy ngoài production.

## 2026-11-28 — v0.4.3, Xóa hẳn hồ sơ đã thu hồi trên LAN

- Bỏ yêu cầu đăng nhập ADMIN theo chính sách LAN. Biên nhận lưu
  `ANONYMOUS_LAN`, xác nhận phía server vẫn kiểm đúng cụm từ và lần thu hồi.
- Cập nhật cảnh báo trong hộp thoại và giới hạn cuộn nền. Giữ giao dịch,
  khóa theo SHA-256, bảo vệ ảnh dùng chung và luồng retry hiện có.
- Thêm chứng cứ xóa mềm/hẳn, ảnh và audit trên candidate Docker riêng.
  Rollout app v0.4.3, giữ DB/volume. Sau rollout đối chiếu 53 hồ sơ và
  54 file, nghiệm thu Edge/Chrome LAN chỉ đọc. Tất cả test xóa dùng hồ sơ
  giả lập trong môi trường cô lập.

## 2026-11-28 — Xóa hẳn hồ sơ đã thu hồi, `BLOCKED_BY_AUTH`

- Thêm menu ADMIN, xác nhận nhập chính xác `XÓA VĨNH VIỄN` và làm mới
  lịch sử theo bộ lọc, tìm kiếm và phân trang hiện tại.
- Thêm API xóa hồ sơ đã thu hồi với quyền mặc định bị khóa. Migration
  4 thêm biên nhận tối thiểu. Cùng giao dịch xóa hồ sơ và audit liên quan,
  sau commit dọn ảnh theo đường dẫn, SHA-256 và tình trạng tham chiếu.
  Upload và cleanup dùng chung khóa SHA. Cleanup lỗi có biên nhận retry.
- PostgreSQL 17.12 riêng restore/migration PASS, pytest 365 PASS, Edge
  và Chrome 55 PASS mỗi browser. Production tiếp tục v0.4.2.

## 2026-11-27 — v0.4.2: OCR nhiều bố cục và tự chọn cấp bậc

- Thêm ROI nền vàng/viền trắng, xác minh nhãn và tách chữ xanh. Giữ REVIEW
  khi candidate bất đồng.
- Mapping v2 cho Nhân viên thông thường cấp 5, ưu tiên chức danh đặc thù.
  UI tự chọn đề xuất, giữ cấp đã xác nhận, hiện cấp bậc trong form legacy.
  Upload trùng ghi rõ đang mở kết quả đã lưu.
- Đồng bộ tag Compose mặc định sau nghiệm thu. 349 pytest PASS, Edge/Chrome
  52 PASS mỗi browser, Docker A/B/C và QA - QC tổng hợp PASS. Live v0.4.2
  bảo toàn 50 hồ sơ, 36 audit hiệu lực và 51 file ảnh.

## 2026-11-27 — v0.4.1: OCR tên và chức vụ nằm ngoài khung

- Định vị cặp dòng tên/chức vụ giữa tiêu đề và tiểu sử. Đọc riêng từng dòng
  trong ngân sách ROI hiện có. Yêu cầu đồng thuận hai lượt đủ confidence.
  Trường thiếu bằng chứng vẫn REVIEW. API preview trả vùng đã ghi nhận.
- Thêm kiểm tra ngữ cảnh ngày công tác và ngày sinh để tránh gán vào Ngày
  gia nhập. Grade từ chức vụ tiếp tục ở trạng thái SUGGESTED chờ xác nhận.
- Kiểm chứng ảnh đầy đủ có sẵn trong Data, ground truth riêng và SHA-256.
  Docker Linux khớp chức vụ 4/5 → 5/5 trên năm poster. Mẫu mới còn thiếu tên
  và ngày gia nhập. Toàn bộ pytest trên PG17.12 riêng 338 PASS, 0 FAIL/SKIP.
- Backup bổ sung fingerprint audit cấp bậc. Kiểm tra đúng vị trí cột ngày
  khi nghiệm thu XLSX Nhân viên mới. Restore, boot rollback và upload poster
  gốc qua Docker API riêng đạt. Rollout v0.4.1 thành công, đối chiếu 44 hồ sơ,
  35 audit hiệu lực và 45 file ảnh. Chi tiết ở [báo cáo](PROMINENT_POSTER_OCR.md).

## 2026-11-27 — v0.4.0: cấp bậc Nhân viên mới và giao diện đối chiếu

- Thêm employee_grade `tmn-grade-v1`, mapping nguyên cụm chức vụ theo thứ tự cụ
  thể, evidence gate ROI/title, SUGGESTED/CONFIRMED/REVIEW. Không sửa extractor,
  classifier, ROI/ranking hay OCR Điều1. Cấp MANUAL giữ nguyên khi OCR/title đổi,
  nhưng cần xác nhận lại. Không tự đoán hoặc backfill hồ sơ cũ.
- Migration3 expand5 cột nullable + grade audit; PATCH atomic/row lock, server
  kiểm grade/confirmation, không nhận status/source tự gán. Preview endpoint thuần
  đề xuất. Draft REVIEW và cập nhật từng phần; grade history trong detail.
- Form4 trường, dropdown10 cấp, explicit confirm rồi save, ảnh gốc bên cạnh,
  responsive; lịch sử8 cột/grade badge. Excel3 sheet, Nhân viên mới5 cột và chỉ
  grade CONFIRMED; Điều chuyển7 cột/phone text/date giữ nguyên. TSV5/7 tương ứng.
- Thêm mapping/evidence/state tests và PostgreSQL grade/audit regression; nâng
  browser tests49 mỗi Edge/Chrome. E2E browser/API/PG17 bằng poster giả lập mới,
  kiểm override/revoke/restore/duplicate/ảnh/Excel và responsive. Full321 pytest
  PASS PG17 riêng, targeted69 PASS, không gộp lượt lặp thành test mới.
- Tạo backup mới43 hồ sơ/35 lifecycle audit/44 file, restore/migrate PG17.12,
  boot rollback bản sao và runtime probe. Build/acceptance exact-image/package,
  rollout app duy nhất có lock và guards; production chỉ nghiệm thu GET/SELECT,
  không thêm fake record. Live v0.4.0/image7b86690ef1ec, DB/volume cũ Healthy,
  fingerprint/hash cũ nguyên, grade legacy NULL/audit mới0.
- Live Edge/Chrome LAN trên máy chủ PASS, CSS/JS200/version hash/4 fields/ROI.
  Windows/Linux cùng4 poster outputs;2 tên còn REVIEW, không tuyên bố tăng độ
  chính xác OCR. Chỉnh metadata báo cáo deployment đọc schema/headers thực thay
  nhãn ghi cứng cũ. READY đã tiêu thụ, không dùng lại.
- Thêm EMPLOYEE_GRADE.md; cập nhật README/handoff/system verification, giữ lịch
  sử. Không đổi Dockerfile/Compose, database volume, ảnh gốc hoặc Agent Skills.

## 2026-11-21 — v0.3.3: ranking confidence, model ROI nhất quán và rollout chỉ đọc

- Tiếp tục các thay đổi ROI v0.3.2. Thêm employee_candidates: normalize0/-1/null/invalid/NaN, kiểm tra bbox/anchor/provenance, tổng hợp whole-field và consensus, không language/source priority tuyệt đối, không ghép từ/đoán dấu; mâu thuẫn giữ REVIEW.
- A/B xác định vie Windows và Debian khác SHA trong khi eng/Pillow/pytesseract giống. Đóng gói model hiện có/Apache license, chọn riêng cho employee ROI, cross-check có giới hạn6 calls; General/Điều1 không đổi. Pin Pillow/pytesseract, build/startup chứng nhận version/hash; checksum READY bao gồm model/JSON, thứ tự POSIX portable.
- Thêm compare_ocr_environments, verify_candidate_runtime, check_candidate_proof; deploy_revocation nhận proof exact image/package/source và chuyển sang nghiệm thu production GET/SELECT. Giữ mọi backup/rollback/data guards. Debug.cache không vào image.
- Full253 pytest PASS PG17 riêng; Edge45/Chrome45 PASS. API Linux/OCR/lifecycle/duplicate/Excel3 kiểm thử thật trên DB/storage mới, không thêm test production. Bốn poster: Docker tên1/4→2/4/chức vụ3/4→4/4/ngày4/4; Windows tên2/4/chức vụ4/4; output4 mẫu khớp, leakage0 và REVIEW4/4. Hai tên chưa exact, không claim100% accuracy.
- Deployment SUCCESS `.cache/ranking-deployment-result.json`, live v0.3.3/image8e771b7e5fdc, DB17.12 Healthy giữ container/volume;38 hồ sơ/35 audit/39 file nguyên fingerprint/hash,0 severe runtime errors. Nghiệm thu LAN chỉ từ máy chủ. Thêm CANDIDATE_RANKING.md, cập nhật README/handoff/verification.

## 2026-11-21 — v0.3.2: information box OCR và review UI

- Thêm employee_region/employee_roi_ocr, detector HSV/biên, spatial token selection/ROI retry/field evidence, crop API memory-only và UI xem khung/cảnh báo theo trường. Giữ parser/OCR Điều1, schema, ảnh và dữ liệu cũ.
- Hai rollout trước CONTINUE đã nghiệm thu thật, report cuối `.cache/deployment-result-20261121-110118-ad22a2ca.json`;209 pytest PASS PG17 riêng,45 frontend mỗi browser. Giữ thêm4 fake revoked tổng cộng qua hai rollout; audit trước CONTINUE ghi38 hồ sơ/35 audit/39 file. CONTINUE v0.3.3 lấy trạng thái này làm baseline và không thêm fake nữa.
- Dấu OCR chưa đúng hoàn toàn; khác biệt model Linux/Windows và source-ranking còn được tiếp tục xử lý trong v0.3.3. Không tuyên bố các tên đã chính xác hoàn toàn.

## 2026-11-21 — v0.3.1: sửa workflow01–04, typed state và cache/classification

- Rebuild DOM upload/classification/result/history theo đúng thứ tự, history cuối main, header/stats gọn. Viết lại CSS thống nhất, bỏ CSS order/override ẩn số bước.
- Thêm state machine10 trạng thái, tách type/classification/extraction/persistence/revocation; reset ảnh mới/ID/fields/source/lifecycle, chặn race, xóa pending preview khi mở lịch sử. UNKNOWN/missing/conflicting type không default transfer hoặc SUCCESS; confirmed employee chỉ3 field, manual chỉ khi cần; verified legacy guard giữ nguyên.
- Backend bổ sung status dimensions, giữ legacy status và persisted data. Classifier anchors-v2 giữ cả title text và bbox thay vì loại title ngoài top45%. Shell no-store + content-hash query JS/CSS, không thêm framework/dependency/schema.
- Baseline180 PASS; sau sửa186 PASS private PG17.12, Edge/Chrome43 PASS mỗi browser. Một lượt PG17 timing failure child.pid3s, rerun tuần tự PASS, không đổi timeout/guard. Thêm real-image Docker readonly probe và live UI/computed styles audit. Parser/OCR/extractor SHA/source giữ nguyên.
- Deployment SUCCESS `.cache/deployment-result-20261121-095957-12e56ca4.json`, app v0.3.1/image e23334e0f164, DB17.12 Healthy/container/volume giữ nguyên. UI LAN, fake lifecycle, Excel3, real samples classification PASS. Audit giữ21 hồ sơ/17 audit/22 files cũ, thêm2 fake revoked; không sửa hồ sơ/ảnh thật hoặc tự restore poster đã thu hồi.
- Thêm docs/UI_CLASSIFICATION_FIX.md, cập nhật README/handoff/verification. OCR mất dấu trong tên/chức vụ poster vẫn cần kiểm tra; không tự đoán chữ. Chưa auth/HTTPS hoặc remote/VLAN acceptance.

## 2026-11-21 — OCR Workspace v0.3, Docker LAN nghiệm thu

- Thêm classifier trước đúng một extractor, UNKNOWN/REVIEW/manual confirmation chống race; parser Điều1 và Tesseract OCR giữ SHA cũ.
- Thêm nhân viên mới3 trường với nhãn/xuống dòng/ngày/confidence/source tối thiểu; không Email hoặc dữ liệu cá nhân ngoài yêu cầu.
- Migration2 cộng thêm metadata/metrics/ngày gia nhập/index, backfill có bằng chứng; giữ business fields/timestamps/OCR JSON/SHA/lifecycle/audit cũ. API typed filter/pagination/statistics/validation.
- XLSX3 sheet Bổ nhiệm trống/Điều chuyển7/Nhân viên mới4, native dates/phone string; giữ helper legacy. Dashboard responsive/filter độc lập/menu dòng/form theo loại/viewer; giữ drop/Ctrl+V/soft delete.
- Full180 PASS PG17.12 riêng; Edge/Chrome31 PASS mỗi browser, benchmark Điều chuyển thật và poster giả lập. Poster thật chưa có; lỗi chức vụ giả lập được trả REVIEW, không tự sửa.
- Backup18 hồ sơ/19 file/10 audit, restore/migrate/rollback boot thật PASS; smoke dùng state=all để kiểm cả revoked, không bỏ guard. Thêm deploy_workspace/nghiệm thu welcome/final audit.
- Deployment SUCCESS `.cache/deployment-result-20261121-091616-f9dbc133.json`: app mới v0.3.0, DB/container/volume giữ nguyên, API/browser LAN thật/fake lifecycle/Excel3 PASS. Audit bảo toàn baseline, thêm2 fake revoked, không sửa hồ sơ nhân sự. Không claim remote/VLAN/accuracy tổng quát.
- Cập nhật README/handoff/system verification và docs/OCR_WORKSPACE.md. Không sửa Dockerfile/Compose/firewall/credentials hoặc xóa DB/volume/ảnh.

## 2026-11-18 ? Ho?n t?t Docker LAN, rollback/backup th?t v? nghi?m thu SUCCESS

- Deployment SUCCESS theo .cache/deployment-result-20261118-143052-39a55b58.json: app m?i/migration1, DB/container/volume v?17 h? s?/18 file c? b?o to?n. API/Edge LAN th?t/fake lifecycle/TSV/XLSX7 c?t/no Email/lo?i revoked PASS, gi?1 fake revoked; kh?ng claim remote m?y/VLAN ho?c thay h? s? th?t.
- Backup m?i .cache/deployment-backup-20261118T043724Z-02678a7c/17records/18files, kh?ng ghi ?? backup c?; snapshot/hash/manifest/restore PostgreSQL17.12/private rollback boot PASS; **141 PASS/0 FAIL/ERROR/SKIP**,1 TestClient deprecation warning, private containers d?ng/volumes gi?.
- Ho?n t?t User b?ng effective-config v? actual UID/GID proof, gi? ID/tag/source label/ENV/startup guard. A/B Desktop labels ch?ng minh bind/port c? ?nh h??ng probe; override metadata ri?ng test, strict pre-start v? runtime actual endpoint/internal network/docker-port checks.
- S?a Compose project/service namespace probe, ki?m production app scope ??ng1; cleanup inspected stopped disposable probes kh?ng -v/-f, th?c t? removed0. S?a PS5.1 progress stderr b?ng native exit-code helper; real tests exit0/7. Gi? hai report deployment FAILED v? b?ng ch?ng rollback an to?n tr??c l?n cu?i SUCCESS.
- Th?m shared FileShare.None lock, immutable READY/revalidation source IDs/backup/core hash/freshness, deploy/complete b?t bu?c READY v? recheck tr??c build. Th?m c?c scripts readiness/runtime/probe cleanup, m? r?ng verifier PG17 v? LAN TSV acceptance; c?p nh?t tests v? t?i li?u. Kh?ng s?a nghi?p v? app/static, Compose/Dockerfile/credentials/firewall.


Chỉ ghi thay đổi đã thực hiện và kiểm tra được. Workspace chưa là Git repository; các entry dưới đây không phải commit/tag phát hành. Chi tiết trạng thái và lệnh kiểm chứng ở [SESSION_HANDOFF.md](SESSION_HANDOFF.md).

## 2026-11-18 14:31 +0700 — Deployment Thu hồi/Khôi phục đã nghiệm thu

- Bằng chứng operator: `.cache/deployment-result-20261118-143052-39a55b58.json`. App container `577377e45827`, image `sha256:443d5f588bf62dc12a1d6f95118fe49edaa125e637d3f8f82f6d0600d8762062`; PostgreSQL Healthy, container/volume DB giữ nguyên.
- Backup đã kiểm chứng; 17 bản ghi và 18 file cũ được đối chiếu bảo toàn. Không sửa hồ sơ nhân sự để thử nghiệm.
- OpenAPI revoke/restore, API thật và giao diện LAN trên browser máy chủ đã PASS; hộp thoại/lý do bắt buộc, thu hồi/khôi phục dữ liệu giả lập, Excel7 cột/loại revoked, ảnh/OCR giữ nguyên; không có runtime ERROR/CRITICAL/Traceback trong cửa sổ rollout. Chưa coi đây là kiểm thử từ máy khác/VLAN khác.
- Giữ thêm đúng1 bản ghi/ảnh giả lập để kiểm toán, kết thúc ở trạng thái đã thu hồi. Không xóa vật lý DB/volume/ảnh; prototype chưa có auth/HTTPS, không Internet.
- Rollback image ID `sha256:0c895599b5170edbbe580790c7b6d5cc9aa6240ff6ba6a573e236af105020459`. Không dùng image cũ không biết lọc revoked sau khi đã có audit thu hồi; không downgrade/xóa schema.


## 2026-11-18 — Sửa CPU hang PowerShell5.1 bằng bằng chứng Docker thật

- Xác định hang tại serializer trường original_stage_exit_codes: Get-Content string mang ETS PSDrive/PSProvider/path graph. Thay đọc log bằng File.ReadAllLines, giữ regex. Tái hiện timeout15s/10s trước sửa; standalone real Docker/PS5.1 sau sửa PASS4344ms. Không báo canonical recursion là root cause.
- Thêm Windows Job supervisor run_rollback_diagnostic.py/windows_job.py, worker suspended/attach/resume và timeout theo đúng process tree; stage/timings và FAILED được lưu khi lỗi. complete_revocation dùng worker riêng/preflight có deadline, ghi failed_stage trước xử lý lỗi và không rollout khi diagnostic thất bại.
- Canonical strip ETS string/giới hạn depth/node/time/reject non-JSON; helper log timing/exit-code không ghi ENV. Giữ guard: khác biệt User null/empty thực tế vẫn cần effective-config proof; rollback/deployment chưa được xác minh.
- Thêm9 test runtime Windows thật và2 guard fixtures User, bổ sung log fixture Get-Content: **29 PASS/0 FAIL/ERROR/SKIP** (20 Docker-mock +9 runtime), parse/compile đạt. Không chạy full pytest/migration trong nhiệm vụ debug.
- Kiểm tra đọc thật: live17 bản ghi/18 file,16 bản ghi/17 file cũ giữ fingerprint/hash; backup16/17 không còn đầy đủ, pre-deploy freshness FAIL an toàn. Không tạo backup mới, xóa/sửa DB/volumes/ảnh hoặc rebuild app. Docker app Running/PG Healthy, web còn cũ.
- Thêm POWERSHELL_DIAGNOSTICS.md; cập nhật handoff và báo cáo triển khai với lệnh diagnostic/two-stage acceptance. Giữ lịch sử IN_PROGRESS cũ; chưa ghi SUCCESS triển khai.

## 2026-11-18 — Chuỗi triển khai và nghiệm thu thật có guard

- Thêm complete_revocation.ps1 điều phối diagnostic, backup freshness/backup mới và restore17 riêng khi cần, verified rollback, rebuild riêng app, nghiệm thu API/Edge LAN/dữ liệu/runtime. Báo cáo stage/timestamp đã loại secrets; chưa nhận kết quả cuối của lần operator chạy, không ghi deployment SUCCESS.
- Thêm accept_deployment.py cho một bản ghi giả lập riêng, can_rollback_app.py chặn rollback image cũ sau lifecycle activity, record_deployment.py chỉ ghi tài liệu khi đủ bằng chứng SUCCESS. Mở rộng check_deployment.py và check_lan_frontend.cjs để kiểm đúng UUID giả lập, giữ16 bản ghi/17 file cũ, Excel7 cột và ảnh/OCR; không thử ghi hồ sơ thật.
- Thêm backup_deployment.py --stage-only/--result-file; backup staged chưa được coi usable trước restore/migration17 PASS. Inspector ghi sanitized report cả khi lỗi. Rollback so cấu trúc JSON và tùy trường hợp yêu cầu daemon chứng minh cấu hình bằng probe không chạy; vẫn giữ guard ID/label/tag/startup/Env, không công bố root cause khi thiếu metadata thật.
- **18 rollback tests PASS**, Windows PowerShell5.1/Docker mock; thêm object-key order/effective daemon-default cases. Python/Node/PowerShell syntax đạt. Không chạy lại full suite để thay thế việc kiểm Docker thật; full suite gần nhất107 PASS, PostgreSQL17 baseline91 PASS là kết quả lịch sử riêng.
- HTTP localhost/LAN trên máy chủ vẫn health200 và OpenAPI chưa revoke/restore tại lần kiểm này. Không xóa DB/volumes/ảnh, thay ứng dụng nghiệp vụ hoặc thay firewall/credentials; đang chờ kết quả rollout bên ngoài sandbox.

## 2026-11-18 — Chẩn đoán commit verification, chưa xác định root cause thật

- Thêm inspect_rollback.ps1: mặc định chỉ inspect image rollback hiện có, xuất ID/reference/tag và boolean/shape startup/Env đã loại values vào .cache; không commit/deploy trừ switch snapshot explicit. Không mở ACL rollout để agent đọc.
- Tách predicate verification thành Get-RollbackCommitVerification và ghi rollback-verification.private.json trước khi fail; giữ guard ID/label/config/Env, không nới hoặc sửa theo phỏng đoán. Chưa có report Docker thật vì sandbox PermissionError với rollout và Docker bị chặn.
- Thêm4 regression (diagnostic read-only/redaction, wrong label, wrong commit-ID) thành16 rollback tests; full runner **107 PASS/0 FAIL/ERROR/SKIP** trên PostgreSQL18.6 riêng, server dừng/data giữ. Mock Docker không được báo như commit/verification thật.
- Cập nhật handoff/REVOCATION/DEPLOYMENT_VERIFICATION/SYSTEM_VERIFICATION với lệnh chẩn đoán ngoài sandbox và điều kiện tiếp tục. Không chạy deployment/commit thật hoặc thay database/volumes/ảnh/credentials;17 file ảnh hash nguyên vẹn. Web vẫn image cũ, chưa báo SUCCESS.

## 2026-11-18 — Sửa rollback image khi recorded ID không tag được

- Sửa deploy_revocation.ps1 và thêm rollback_image.ps1: inspect container/image riêng, tag đúng image đã đối chiếu Id/config hoặc commit từ đúng running app; verify image ID/tag/label/startup/Env trước metadata và rebuild. Không export/import hoặc bỏ guard rollback.
- Thêm tag/thư mục UUID, ACL rollout hạn chế, metadata imageID thực/method/provenance/startup; không log Env/raw inspect, image chỉ local. Giữ backup DB/ảnh riêng vì commit không gồm mount data.
- Thêm12 test PowerShell5.1/mock Docker cho tag/reference/commit/failure/sai config và gate không rebuild; **12 PASS**. Full runner **103 PASS/0 FAIL/0 ERROR/0 SKIP** trên PostgreSQL18.6 riêng, server đã dừng; không nhận là real Docker commit hay103 PG17 tests.
- Cập nhật handoff/REVOCATION/DEPLOYMENT_VERIFICATION/SYSTEM_VERIFICATION, ghi lần operator tag thất bại và cách chạy lại. Không chạy deployment/commit production trong nhiệm vụ sửa; không đổi app/database/Compose/volumes/ảnh/credentials. Health live200, hash17 file storage nguyên vẹn.
- Pre-check chỉ đọc cuối PASS: PostgreSQL17.12,16 bản ghi/fingerprint và17 file khớp backup;5 tài liệu UTF-8/code fences/liên kết nội bộ hợp lệ.

## 2026-11-18 — Kiểm chứng backup/migration PostgreSQL17 và chuẩn bị rollout

- Người dùng chạy verifier ngoài sandbox; agent xác minh manifest/summary/JUnit: restore vào PostgreSQL17.12 riêng, fingerprint16 bản ghi/ảnh, migration/idempotence và **91 PASS/0 FAIL/ERROR/SKIP**, container test dừng/volume giữ. Backup_complete chuyển true từ bằng chứng thực, vẫn giữ lỗi native18.6 trong lịch sử.
- Thêm check_deployment.py kiểm before/after chỉ đọc, deploy_revocation.ps1 để operator giữ image rollback/kiểm mounts/update riêng app, check_lan_frontend.cjs browser read-only chặn request ghi. Syntax đạt; pre-check thật xác nhận live16 bản ghi và17 file nguyên vẹn.
- Cập nhật handoff/báo cáo/REVOCATION/SYSTEM_VERIFICATION; chờ rollout qua terminal có Docker CLI, chưa đánh dấu app/live migration/UI LAN mới hoàn thành.

## 2026-11-18 — Pre-deploy, backup host và dừng trước rollout

- Xác nhận SQL chỉ đọc DB live PostgreSQL 17.12, 16 documents/schema cũ. Docker CLI/pipe bị từ chối; app localhost health vẫn 200, chưa thay deployment/database.
- Thêm backup_deployment.py: pg_dump snapshot READ ONLY và fingerprint, copy/kiểm hash storage và ảnh đang phục vụ, restore vào cluster native mới. Đã tạo dump 13.878 byte và backup 17 file/11.224.457 byte trong .cache; không đưa dữ liệu backup lên Git.
- Phát hiện restore native18.6 FAIL do pg_attver trong archive; giữ backup nhưng chưa đánh dấu usable, dừng rollout theo yêu cầu. Không sửa archive để bỏ lỗi hoặc thay version PostgreSQL production; private restore server đã dừng.
- Thêm verify_postgres17_backup.py để chạy ngoài terminal có Docker CLI: image DB chính xác, container/volume riêng, restore/migration và full pytest, stop test/giữ data; chưa chạy được trong sandbox. Không có lệnh tự cập nhật app trong script kiểm chứng này.
- Thêm .dockerignore bảo vệ .cache/.env/ảnh khỏi build context. Sửa harness tests và verify_system cho host/container port mapping; chạy lại **91 PASS, 0 FAIL/ERROR/SKIP** trên PostgreSQL18.6 riêng. Không nhận đây là PASS PG17/Docker hoặc browser/LAN mới.
- Tạo DEPLOYMENT_VERIFICATION.md, cập nhật handoff/REVOCATION/SYSTEM_VERIFICATION với blocker, backup thật và bước tiếp/rollback. Không đổi application source, Compose, Dockerfile, credentials/.env, firewall hoặc volumes production.

## 2026-11-18 — Thu hồi/khôi phục Quyết định, prototype nội bộ

- Thêm metadata revoked_at/revoked_reason/revoked_by nullable và bảng document_lifecycle_events; actor NULL vì chưa có auth, không tin danh tính client. Giữ OCR status độc lập, không xóa bản ghi/ảnh/JSON hoặc thay SHA.
- Thêm runner migration version 1 cộng cột/bảng trong transaction, advisory lock và lock_timeout; bảo toàn schema/dữ liệu cũ, không Alembic hoặc downgrade xóa dữ liệu. Chỉ chạy migration trong PostgreSQL test riêng ở phiên này.
- Thêm API revoke/restore có validation, kiểm cùng nguồn/header (không phải phân quyền), 403/404/409, khóa dòng và audit transaction; chặn PATCH revoked, duplicate upload không tự khôi phục. Danh sách mặc định active, state filter/count; XLSX luôn active/7 cột.
- Thêm nút/hộp thoại xác nhận/lý do, bộ lọc/nhãn/read-only/audit, thông báo lỗi và khôi phục; Copy kiểm lại server, luôn bỏ revoked. Giữ upload/kéo thả/Ctrl+V, 6 field và Excel không Email.
- Baseline chạy lại 67/67 PASS; cuối **91 pytest PASS/0 FAIL/0 ERROR/0 SKIP**, gồm 34 integration thực PostgreSQL 18.6 (24 ca mới); **Edge 26/26 và Chrome 26/26 PASS**, browser API mock. Kiểm migration legacy/idempotence/rollback, concurrency, ảnh/JSON giữ nguyên, duplicate và XLSX phone text.
- Review Dockerfile/Compose giữ nguyên; deployment localhost health 200 nhưng OpenAPI chưa có endpoint thu hồi. CLI không dùng được trong sandbox, chưa rebuild/rollout hoặc sửa database production. Không thay firewall, credentials/.env, requirements hoặc dữ liệu ảnh thật.
- Tạo REVOCATION.md; cập nhật README, handoff và SYSTEM_VERIFICATION với phạm vi prototype LAN chưa auth/không Internet, hạn chế audit và hướng dẫn backup/rebuild riêng app. Không tuyên bố feature đã hoạt động trong container hiện tại.
- Validation cuối: UTF-8/code fences/liên kết nội bộ 5 tài liệu đạt; node --check và compileall đạt; SHA-256 storage/images và Dockerfile/Compose không đổi.

## 2026-11-17 — Kiểm tra Docker/LAN và tài liệu vận hành

- Tạo LAN_DEPLOYMENT.md với bằng chứng HTTP/health localhost và host dùng IP LAN đều 200, card Wi-Fi vật lý 192.168.2.188/22, listener app/DB, firewall, power và các giới hạn chưa kiểm chứng. Người dùng báo health từ máy khác “Đã ok”; chưa có VLAN/response chi tiết, không xác nhận toàn công ty.
- Ghi blocker: chưa authentication/authorization/HTTPS/CIDR phê duyệt; app đang publish mọi interface, rule Docker Public cho phép Any nguồn/cổng. Theo chỉ dẫn mới, chỉ tiếp tục localhost với dữ liệu giả lập, chuẩn bị phương án IT cô lập và giới hạn mạng; không tự áp dụng.
- Thêm hướng dẫn IT kiểm Docker runtime/mounts, firewall theo subnet được duyệt, DNS/TLS/SSO, nhiều VLAN, boot/power, backup DB kèm ảnh và restore test riêng. Chưa chạy Docker CLI inspect, reboot/recreate hoặc backup/restore.
- Sửa README URL Docker thành cổng 8001, phản ánh mapping hiện tại và ghi lỗi start_windows.bat vẫn mở 8000; thay ví dụ backup redirect binary bằng runbook dùng file + compose cp, bảo vệ .env hiện có trong lệnh mẫu. Cập nhật handoff và ưu tiên go-live.
- Không sửa source ứng dụng, Dockerfile/Compose, script khởi động, firewall, database/volumes/ảnh hoặc power policy. Không chạy lại pytest/OCR/write tests; kết quả suite trước được giữ dưới dạng lịch sử.
- Validation 4 tài liệu: UTF-8/code fences/liên kết nội bộ đạt; SHA-256 snapshot 15 file app/static/Docker/storage không đổi trong bước cập nhật tài liệu; health localhost cuối phiên tiếp tục HTTP 200.

## 2026-11-17 — Nâng cấp Điều 1, SĐT và kiểm chứng ảnh thật

- Xác nhận lại baseline 27/27 trước sửa; nâng OCR sang PSM 3 sau so sánh ảnh thật, giữ thứ tự page/block/paragraph/line và thêm word offsets/boxes/confidence, giữ API tuple ocr_image cũ.
- Nâng parser: giữ SĐT sau ngày trong Điều 1, nhận nhãn Việt/Anh và các phân cách, +84/landline; từ chối số thiếu/nhập nhằng, REVIEW khi confidence thấp; chặn Điều 2/3/footer và dẫn chiếu giả tiêu đề.
- So khớp mốc bỏ dấu nhưng giữ giá trị nguồn; trường thiếu trả null, adapter bảo toàn cột NOT NULL và DATE; không cần migration hoặc thay schema production.
- Lọc Email khỏi OCR text nghiệp vụ lưu/hiển thị và các giá trị trả API; giữ ảnh gốc; không thêm Email vào model, form, JSON fields hoặc Excel.
- Thêm openpyxl vào dependency dev và test XLSX roundtrip 7 cột, ô trống/phone text; thêm Normal style cho workbook. Không thêm dependency runtime cho xuất Excel.
- Thêm regression SĐT/OCR/API/TSV và script kiểm chứng ảnh thật opt-in trên cluster test riêng; bảo vệ thư mục Data/ bằng Git ignore.
- Kết quả: 67 pytest PASS/0 FAIL/0 ERROR/0 SKIP, Edge 17/17, Chrome 17/17; ảnh thật 6/6 field CORRECT, PostgreSQL/original/duplicate/XLSX PASS, server test đã dừng và không xóa database.
- Cập nhật handoff/verification; chỉ ghi tổng hợp, không ghi dữ liệu nhân sự hoặc raw OCR thật vào tài liệu version control.

## 2026-11-17 — Kiểm chứng hệ thống

- Tạo .venv Python 3.12.14; sau khi cài requirements-dev bên ngoài sandbox, xác nhận pip check đạt và chạy được toàn bộ pytest.
- Thêm 4 regression thiếu Điều 2; sửa app/parser.py để cắt trước Điều 3 nhưng cảnh báo REVIEW khi thiếu Điều 2. Trước sửa 3/4 regression thất bại; sau sửa cả 12 bài parser PASS.
- Thêm tests/test_system_integration.py cho PostgreSQL/Tesseract thật, ảnh giả lập, duplicate, update/export, invalid upload, OCR failure, rollback, mất kết nối và lỗi refresh sau commit.
- Test refresh sau commit phát hiện ảnh bị xóa dù bản ghi đã commit. Sửa app/main.py giữ ảnh khi DB/response lỗi; kiểm chứng retry sau rollback và sau commit. File orphan được giữ cho đối soát, không thêm cleanup tự động.
- Thêm scripts/verify_system.py: tạo cluster/DB test mới trong .cache, xác minh data_directory, chạy full pytest rồi dừng đúng server test; không xóa database.
- Thêm scripts/codex-project.ps1 và 2 test CLI: workaround state riêng cho version/skills-list, nhận đủ 5 skill project. Chưa sửa quyền Windows/profile hoặc xác minh resume lịch sử người dùng.
- Thêm pytest.ini và báo cáo SYSTEM_VERIFICATION.md; cập nhật handoff, báo cáo validation và hướng dẫn test trong AGENTS.md.
- Lượt cuối 27 PASS, 0 FAIL, 0 ERROR, 0 SKIP. Không sửa schema, requirements, OCR engine, frontend hoặc dữ liệu production; không xóa database.

## 2026-11-17 — Thiết lập session handoff

- Tạo docs/SESSION_HANDOFF.md: kiến trúc, trạng thái công việc, lỗi/giới hạn, kết quả tests thực, skills, ưu tiên tiếp theo, lệnh khởi động và cách tiếp tục phiên.
- Tạo tài liệu CHANGELOG.md này; thêm logs/.gitkeep, tách runtime logs khỏi tài liệu và thêm quy tắc bỏ runtime logs cùng thư mục .cache/ trong .gitignore.
- Bổ sung quy trình đọc/cập nhật handoff vào AGENTS.md; chuyển liên kết 4 skill sang bản đã cài sau khi xác minh hash.
- Bổ sung cập nhật trạng thái vào agent-skills-package/VALIDATION.md, giữ nguyên lịch sử lỗi quyền ghi.
- Xác nhận hiện có 4 skill chuyên biệt trong .agents/skills/ với SHA-256 khớp bản đóng gói; phiên handoff không cài lại hay chỉnh các skill.
- Chạy frontend trên Edge 157.0.4341.60 và Chrome 157.0.8103.79: mỗi browser 16/16 pass, API mock. Chạy 8 test parser qua unittest wrapper: 8 pass; pytest toàn suite không chạy được vì thiếu pytest.
- Tái hiện ca parser thiếu Điều 2/có Điều 3 trả SUCCESS với 0 warning; ghi backlog, chưa sửa parser.
- Không chỉnh source/tests/dependencies ứng dụng, không khởi động app hoặc thay database trong nhiệm vụ này.

## 2026-11-17 — Các thay đổi đã có từ giai đoạn trước

Đã đối chiếu file hiện hữu, snapshot frontend cục bộ và lịch sử thao tác trong phiên; không xác định được commit hoặc lịch sử Git.

- Chỉnh static/app.js, static/index.html và static/style.css cho kéo thả/Ctrl+V, validation ảnh, preview/phóng to, keyboard/accessibility, responsive và quản lý trạng thái/request frontend.
- Thêm tests/frontend.test.cjs và package.json cho kiểm thử frontend bằng Playwright.
- Tạo bốn SKILL.md trong agent-skills-package/skills/: vietnamese-ocr-engineer, decision-kie-engineer, postgresql-data-engineer và ocr-qa-engineer; thêm AGENTS.md và báo cáo VALIDATION.md.
- Lúc tạo skill và lần Copy-Item sau đó, ghi vào .agents bị từ chối; đến lúc kiểm tra handoff thì file đã có ở đích. Không quy việc cài thành công cho agent khi không có bằng chứng thao tác.
- Skill modern-web-guidance không được sửa trong các nhiệm vụ này.
