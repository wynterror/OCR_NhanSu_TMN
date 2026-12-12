# Kiểm chứng OCR Nhân viên mới v0.4.5

Baseline là image LAN v0.4.4 `92969fa81a38`. Bản so sánh là candidate
v0.4.5 `279b1723b932`, cùng Tesseract 5.3.0 và cùng traineddata. Bộ đo
có 9 poster gốc duy nhất. Ca 02 thuộc sáu poster của benchmark v0.4.2.
Mẫu Điều 1 là mẫu đối chứng riêng. File gốc được đối chiếu SHA-256.

## Nguyên nhân và bằng chứng

| Ca | Nguyên nhân | Kết quả kiểm thử Linux |
|---|---|---|
| 01 | Ngưỡng bão hòa bỏ sót viền nhạt. Fallback từ nhãn trải x=0–1456 và ghép cả token OCR ngoài khung. Token dư ở x≈918, trong khi viền kết thúc x≈562. | Detector khôi phục bốn cạnh, crop kết thúc x=560. Phần dư biến mất, chức vụ và ngày khớp nhãn, đề xuất Cấp 5. Họ còn thiếu dấu và cần REVIEW. |
| 02 | Có vùng tên đã định vị nhưng Tesseract chưa đọc được chữ nghệ thuật với hai lượt đủ đồng thuận. | Chức vụ và Cấp 2D giữ nguyên. Tên để trống và tiếp tục REVIEW. Ngày bắt đầu công tác tại dự án không điền vào ngày gia nhập công ty. |
| 03 | Chức vụ đọc đúng nhưng xung đột OCR làm bộ tính cấp bậc từ chối gợi ý và form để trống. | Họ tên, chức vụ và ngày đều khớp nhãn. Cấp 3A là đề xuất cần xác nhận, kể cả với hồ sơ cũ. |
| 04 | Heading đọc thiếu, dòng tên đọc thiếu hoặc yếu và glyph nền lẫn vào dòng chức vụ. Đường định vị cũ không nhận được cặp dòng đủ điều kiện. | Dùng khoảng giữa heading, chức vụ và khối tiểu sử. Hai lượt crop độc lập đọc đúng chức vụ, đề xuất Cấp 2C. Tên vẫn cần REVIEW. Ảnh không ghi ngày gia nhập công ty nên giá trị ngày là null. |

Các ca 01, 03, 04 có hồ sơ lưu theo SHA. Upload trùng mở lại dữ liệu đã
lưu. API tính gợi ý cấp bậc khi đọc và không tự viết lại OCR hoặc cấp đã
xác nhận. Các ca chữ nghệ thuật đã thử ngưỡng màu, resize, PSM và hai
profile Tesseract trong crop. OCR Windows có sẵn chỉ hỗ trợ `en-US` trên
máy thử. Chưa có bộ máy thứ hai tiếng Việt đã sẵn sàng để so sánh.

## Benchmark và regression

| Chỉ số trên 9 poster | v0.4.4 | v0.4.5 |
|---|---:|---:|
| Họ tên exact match | 4/9 | 4/9 |
| Chức vụ exact match | 8/9 | 9/9 |
| Ngày gia nhập exact match, gồm null đúng nhãn | 9/9 | 9/9 |
| Cấp đề xuất đúng theo nhãn | 2/9 | 9/9 |
| Có hậu tố thừa trong giá trị | 1 | 0 |
| Điền nhầm trường có nhãn null | 0 | 0 |
| Median OCR mỗi poster | 1,73 giây | 2,09 giây |
| CER tên và chức vụ | 16,88% | 9,38% |
| WER tên và chức vụ | 22,97% | 13,51% |

Tỷ lệ false positive tổng quát chưa đo vì không có bộ ảnh âm được gán
nhãn. RAM là `memory.peak` theo cgroup cho từng ảnh trước/sau khi có số
đo riêng. Ví dụ ca 01 giảm 153,59 xuống 78,68 MiB. Bản baseline kế thừa
của sáu poster chỉ có peak tổng của lượt chạy, không gán cho từng ảnh.
Peak của mỗi lượt trên candidate nằm trong khoảng 78,68–102,17 MiB.
Field-level exact match dùng NFC, giữ dấu. `anh.jpg` khớp sáu trường và
văn bản Điều 1 với baseline.

Báo cáo chi tiết mỗi ảnh nằm trong `.cache/v045-linux-benchmark/report.json`.
Nhãn và giá trị nhận diện chỉ ở bản `report.private.json` trong cùng thư
mục. Bằng chứng chọn trường trong API có nguồn, hộp OCR, hộp crop, cấu
hình, confidence và lý do REVIEW. Bằng chứng này không chứa giá trị tên
hoặc chức vụ. Bbox của token đè nhẹ vào đệm trắng được cắt về ảnh crop.
Token tách rời hoặc từ vùng ngoài bị loại. Mỗi đề xuất cấp bậc vẫn phải
được xác nhận qua quy trình hiện có trước khi xuất Excel.

## Nghiệm thu

Ngày 2026-11-30, image candidate được đưa lên LAN sau khi 389 pytest, proof
Docker Linux, restore/rollback PostgreSQL 17.12 và READY đều đạt. Edge và
Chrome mỗi trình duyệt đạt 59 bài với API giả lập, sau đó chạy kiểm tra chỉ
đọc trên bản live. Dữ liệu ghi và xóa trong regression dùng stack cô lập.
Xem [kết quả triển khai và đường dẫn bằng chứng](SYSTEM_VERIFICATION.md).
