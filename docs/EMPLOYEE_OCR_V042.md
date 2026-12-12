# OCR Nhân viên mới và cấp bậc v0.4.2

Ngày 2026-11-27. Deployment SUCCESS tại http://192.168.2.188:8001.
Live đầu phiên chạy v0.3.2 qua tag `ocr_quyet_dinh-app`. Benchmark dùng
image v0.4.1 đã lưu làm mốc. Workspace thiếu Git metadata.

| Lỗi | Nguyên nhân và bằng chứng | Thay đổi | Kiểm thử |
|---|---|---|---|
| Tên/chức vụ trống ở nền vàng | Baseline phân loại đúng và đọc ngày nhưng bỏ sót hai dòng chữ xanh, ROI rỗng | Tìm viền trắng gần nền vàng, kiểm tra bốn cạnh và vùng màu bên trong, xác minh hai nhãn. OCR mask chữ xanh và đọc lại dòng yếu ở chế độ tăng tương phản | Ảnh 6 gốc và API Docker trả đủ ba trường, crop đúng vùng |
| Dấu tên sai hoặc tên trống | Candidate bất đồng về dấu trên poster khung. Tên nghệ thuật phát sáng thiếu lượt đọc nhất trí | Đo lại crop với các biến thể màu, scale và PSM. Giữ dấu theo kết quả đã quan sát và giữ REVIEW khi bất đồng | Sáu poster gốc trên Linux, đối chiếu kết quả với Windows |
| Chức vụ dính lời chào | Không tái hiện trên v0.4.1. OCR toàn ảnh có thể đánh mất ranh giới của khung | Chỉ lấy token nằm trọn vùng. Dùng đọc toàn ảnh làm fallback khi các lượt trong khung chưa đủ đồng thuận | Test token vượt khung, chức vụ nhiều dòng và benchmark leakage |
| Nhân viên QA - QC, Nhân viên giám sát thiếu cấp | Mapping v1 chỉ có cụm nhóm Cán bộ nhân viên cấp 5. Trên một poster khung, OCR toàn ảnh mất dấu dù nhiều lượt crop nhất trí | Mapping v2 ưu tiên chức danh đặc thù trước Nhân viên thông thường cấp 5, giữ điều kiện bằng chứng chức vụ | Grade unit, upload QA - QC tổng hợp và poster thật Nhân viên giám sát |
| Ô Cấp bậc biến mất | HTML live v0.3.2 thiếu `gradePanel`. UI v0.4.1 cũng đổi hồ sơ NEW_EMPLOYEE thiếu trạng thái phân loại sang UNKNOWN | Giữ bốn trường theo loại NEW_EMPLOYEE và khóa lưu khi loại còn cần xác nhận. Đồng bộ tag Compose sau nghiệm thu | Edge/Chrome ở 1920, 1366, 768 và 390 px, giao diện LAN và hồ sơ cũ |
| Upload trùng hiện dữ liệu cũ | 5/6 ảnh có hồ sơ đã lưu cùng SHA, một số trường khác OCR mới | Hiển thị thông báo mở lại hồ sơ đã lưu và OCR không chạy lại | Duplicate qua API độc lập và SELECT đối chiếu trên LAN |
| Chức vụ đổi sau xác nhận | Lựa chọn đã xác nhận từ mapping có thể bị thay ngay trước khi người dùng xác nhận lại | Giữ mã cũ, đưa gợi ý mới riêng và cho phép áp dụng tường minh. Audit theo giao dịch | Grade unit, PostgreSQL và Edge/Chrome |

Docker Linux trên sáu poster thật: phân loại **6/6**, tên **2/6 → 3/6**,
chức vụ **5/6 → 6/6**, ngày gia nhập **6/6 → 6/6** gồm một null đúng nhãn.
Cả sáu còn REVIEW. Leakage theo kiểm thử **0/6**. Windows và Linux trả cùng
giá trị trường trên cả sáu poster. Sáu trường Điều 1 trùng baseline và trùng
parser trực tiếp. Peak RAM từng ảnh được đo riêng trong cgroup, khoảng
84,5–86,6 MiB. SHA, ground truth, giá trị thực tế, grade, thời gian và peak
từng ảnh nằm trong `.cache/v042-poster-benchmark.private.md`.

Mẫu nền vàng cho đủ ba trường đúng nhãn. Các lượt đọc chức vụ còn mâu
thuẫn về dấu nên grade vẫn REVIEW. Chức vụ đã đối chiếu cho mã 3A. Ảnh 5
còn thiếu tên nghệ thuật. Hai tên poster khung cần đối chiếu, trong đó
nhãn ảnh 1 trong workspace khác chính tả theo yêu cầu hiện tại. Ca ảnh gốc
của nhân sự trong ảnh mẫu thứ 7 là NOT TESTED. Đường dẫn đề nghị `Data/chao_mung_7.png`.

- **349 pytest PASS, 0 FAIL/ERROR/SKIP**, PostgreSQL 17.12 riêng. Edge và
  Chrome **52 PASS mỗi browser**. API Docker Linux thực trên A/B/C và ca
  QA - QC chữ in tổng hợp tự chọn cấp 5 ngay khi upload. Kiểm xác nhận,
  lưu, manual override, audit, thu hồi/khôi phục và duplicate đều đạt.
- Excel đúng 3 sheet. Bổ nhiệm trống, Điều chuyển 7 cột giữ số 0 điện thoại,
  Nhân viên mới 5 cột. Chỉ trường đủ điều kiện hiệu lực và xác nhận mới xuất.
- Backup `.cache/deployment-backup-20261127T100245Z-55e45a6e`, SHA dump
  `75bbe6679937fceb624ab1ed8915d5299519de627c3188ccf5b4db211f4f42de`.
  Restore, migration lặp và boot rollback PG17 đều PASS. Lượt đầu hết subnet
  Docker. Đã xác minh và gỡ đúng một mạng rollback test rỗng trước khi chạy lại.
- Rollout chỉ app. Image `6688ef8fda92` và tag Compose mặc định cùng digest.
  PostgreSQL Healthy, schema 3, cùng container/volume. Đối chiếu fingerprint
  50 hồ sơ, 36 audit hiệu lực, 0 audit cấp bậc và SHA của 51 file ảnh đạt.
- Nghiệm thu live Edge/Chrome bằng GET từ máy chủ, CSS/JS 200, 0 lỗi console.
  Chưa kiểm lại từ máy khác/VLAN. Proof `.cache/v042-release-proof.json`,
  kết quả `.cache/v042-deployment-result.json`, đối chiếu SHA
  `.cache/v042-duplicate-comparison.private.json`.
- Metadata rollback `.cache/rollout-20261127-171426-4fead6e3/before.json`.
  Nếu quay lại, dùng image rollback với Compose override chỉ app, giữ DB,
  schema và storage. READY của lượt này đã dùng.

Tệp đã sửa:

- OCR và API: `app/employee_region.py`, `app/employee_roi_ocr.py`,
  `app/employee_grade.py`, `app/main.py`.
- Giao diện: `static/index.html`, `static/app.js`.
- Tests: `tests/test_employee_grade.py`, `tests/test_employee_spatial.py`,
  `tests/test_system_integration.py`, `tests/frontend.test.cjs`.
- Nghiệm thu: `scripts/verify_candidate_runtime.py`,
  `scripts/run_grade_browser.py`, `scripts/verify_grade_browser.cjs`,
  `scripts/deploy_revocation.ps1`.
- Tài liệu: README, SESSION_HANDOFF, CHANGELOG, EMPLOYEE_GRADE,
  SYSTEM_VERIFICATION và báo cáo này.
