# OCR poster Nhân viên mới có tên và chức vụ ngoài khung

Ngày 2026-11-27. Bản v0.4.1 đã nghiệm thu trên Docker LAN.

Ảnh đầy đủ có sẵn tại `Data/chao_mung_5.jpg`, JPEG 1325 × 1440, 246199 byte.
SHA-256 `668997292dba39289f401dcbe7249b6ecd4de1dda08c662b4f343e915e691867`.
`Data` là thư mục mẫu riêng và được loại khỏi Git/Docker build. Ground truth
do người dùng cung cấp đã được đối chiếu trên ảnh. Nhãn ở
`.cache/prominent-poster-groundtruth.json`. Bộ so sánh dùng thêm bốn poster
đã gán nhãn và một ảnh Quyết định. Workspace hiện thiếu Git metadata.

## Chẩn đoán

Trên v0.4.0, Tesseract toàn trang nhận ra tiêu đề đủ để phân loại NEW_EMPLOYEE
trên Windows và Linux. Các hộp từ ở dòng tên và chức vụ cũng xuất hiện, nhưng
chữ cách điệu, hiệu ứng sáng và một mảnh đồ họa cạnh chức vụ làm kết quả OCR
dòng thiếu chính xác. Tên và chức vụ nằm ngoài khung tiểu sử. Bộ trích xuất cũ
không tạo vùng cho cặp này vì không có viền bọc hai trường hoặc cặp nhãn
họ tên và chức vụ, nên không có lượt OCR riêng nào cho hai dòng.

Nhánh mới chỉ chạy khi nhánh trích xuất hiện có chưa lấy được tên hoặc chức vụ
nào. Nó dùng tiêu đề OCR và nhãn mở đầu tiểu sử để giới hạn vùng tìm, rồi yêu
cầu đúng một cặp dòng có cách xưng hô ở dòng tên và dòng chức vụ ngay dưới.
Hai dòng phải gối nhau theo chiều ngang, có khoảng cách phù hợp với chiều
cao chữ và nằm trước phần tiểu sử. Từng vùng được cắt riêng từ hộp OCR toàn
ảnh. Ảnh không đủ bằng chứng bố cục vẫn REVIEW.

Đọc lại tên bằng mask chữ sáng và grayscale đảo màu. Đọc chức vụ bằng PSM 7,
model `fast/vie` đã có và mask kênh đỏ ở 1×, 2× để giảm quầng sáng xanh.
Hai lần đọc một trường cần nhất trí và đạt ngưỡng confidence của Candidate
Ranking. Bản thử các ngưỡng kênh màu, grayscale, PSM 7/13 và các tỷ lệ phóng
cho thấy chức vụ ổn định ở hai cấu hình đã chọn. Tesseract vẫn chưa đọc được
tên nghệ thuật đủ chắc, nên trường tên để trống và người dùng đối chiếu ảnh.
Tổng ngân sách ROI dùng chung vẫn tối đa 6 lượt/20 giây.

Grade tiếp tục áp dụng mapping `tmn-grade-v1` sau khi xác minh chức vụ.
Ngày gia nhập chỉ dùng ngữ cảnh gia nhập. Parser dừng trước ngữ cảnh sinh
nhật hoặc công tác và chỉ nhận ngày tiếp dòng nếu dòng đó là một ngày đứng riêng.
API xem vùng đọc trả crop của cặp tên/chức vụ, gồm đúng vùng đã ghi nhận.

## Kết quả

| Chỉ số Docker Linux | v0.4.0 | v0.4.1 |
|---|---:|---:|
| Phân loại NEW_EMPLOYEE trên năm poster | 5/5 | 5/5 |
| Họ tên khớp chính xác | 2/5 | 2/5 |
| Chức vụ khớp chính xác | 4/5 | 5/5 |
| Ngày gia nhập khớp nhãn, gồm một null | 5/5 | 5/5 |
| Poster mới có grade 2D, SUGGESTED | Không | Có |
| Hồ sơ REVIEW | 5/5 | 5/5 |
| Phát hiện nội dung lọt từ ngoài vùng theo bộ kiểm thử | 0/5 | 0/5 |
| Thời gian xử lý mẫu mới trong bộ sáu ảnh | 0,78 s | 1,15 s |
| Cgroup memory.peak của bộ sáu ảnh | 137,0 MiB | 137,2 MiB |

Lượt Windows trên cùng poster và ảnh Quyết định cho kết quả trường giống
Linux. Thời gian mẫu mới 0,77 → 1,57 giây, peak RSS lấy mẫu cả cây Python
và Tesseract khoảng 210 MiB ở cả hai bản. Các số đo là lượt chạy đơn trên máy
chủ, peak thuộc cả lượt chạy. Tên của mẫu mới vẫn thiếu ở cả hai OS.
Bốn poster cũ trả cùng giá trị trước/sau và Điều 1 trả cùng sáu trường.
Kết quả Linux và Windows được lưu trong `.cache/prominent-*.log`, mỗi log
trỏ tới thư mục OCR riêng. Raw OCR và hộp từ chỉ ở báo cáo private.

**338 pytest PASS, 0 FAIL, 0 SKIP** với PostgreSQL 17.12 cô lập.
Docker Linux API với poster thật kiểm upload toàn ảnh, loại tài liệu, grade
SUGGESTED, REVIEW, ngày null, SHA ảnh gốc và kích thước crop. Cùng image chạy
OCR poster có khung, Điều 1, Excel ba sheet 7/5 cột, xác nhận và override grade,
thu hồi/khôi phục và kiểm SHA trùng trên dữ liệu giả lập riêng. Edge trên
máy chủ qua URL LAN đã kiểm luồng 01–04, bốn trường và xem vùng đối chiếu.

## Triển khai và đối soát

Live tại http://192.168.2.188:8001. App image
`sha256:740ba5a8340d7dc05944ccb7ddaa7abdded2059c4408ae567efe6b0ad1185b26`.
PostgreSQL 17.12 Healthy, schema 3, cùng container và volume. Rollout chỉ
thay app. Đã đối chiếu fingerprint của 44 hồ sơ, 35 audit hiệu lực, 0 audit
cấp bậc và SHA của 45 file lưu trữ. Kiểm tra live dùng GET/SELECT. Hồ sơ có
cùng SHA đã tồn tại, nên upload lại sẽ mở hồ sơ cũ. Có thể sửa tên/chức vụ
trên hồ sơ, xác nhận cấp bậc và nhập ngày gia nhập khi có nguồn chính thức.

Backup tại `.cache/deployment-backup-20261127T093729Z-da1cceff`.
Dump SHA-256 `6efa603b485c4bae100ac30dbc7ec9f2aacd23b755950c7aac0302e6b95a975e`.
Restore PG17, migration lặp và boot rollback trên bản sao đều PASS. Lượt boot
đầu gặp giới hạn subnet của Docker. Đã kiểm tra và gỡ một bridge test cũ rỗng,
sau đó thực hiện lại thành công. Rollback app có metadata tại
`.cache/rollout-20261127-164217-3f4aee02/before.json`. Dùng image rollback
cục bộ với Compose override và `up -d --no-build --pull never --no-deps app`
khi cần, đồng thời giữ volume và storage. READY của rollout này đã được dùng.

- Nghiệm thu private API `.cache/prominent-real-candidate-proof.json`
- Nghiệm thu production `.cache/prominent-deployment-result.json`
- Restore, rollback và pytest `.cache/system-verification-acaf317b268d461090c37abcc59087bd/summary.json`

Mã ứng dụng được sửa gồm `app/employee_prominent.py` (mới),
`app/employee_roi_ocr.py`, `app/new_employee_extractor.py` và `app/main.py`.
Kiểm thử ở `tests/test_employee_prominent.py` (mới) và
`tests/test_new_employee.py`. Công cụ kiểm chứng/triển khai được cập nhật
gồm `scripts/compare_ocr_environments.py`, `scripts/verify_candidate_runtime.py`,
`scripts/run_grade_browser.py`, `scripts/backup_deployment.py` và
`scripts/check_deployment.py`. Tài liệu kèm theo gồm `README.md`,
`docs/SESSION_HANDOFF.md`, `docs/CHANGELOG.md` và `docs/SYSTEM_VERIFICATION.md`.
