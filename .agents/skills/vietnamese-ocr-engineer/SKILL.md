---
name: vietnamese-ocr-engineer
description: Chẩn đoán và cải thiện OCR tiếng Việt, chất lượng ảnh, thứ tự dòng, bounding boxes, confidence và hiệu năng Tesseract của project OCR Quyết định. Dùng khi sửa pipeline OCR hoặc đánh giá preprocessing; không dùng cho thay đổi parser thuần văn bản, schema hay frontend.
---

# OCR tiếng Việt cho Quyết định điều chuyển

## Đọc đúng điểm tích hợp

Các liên kết dưới đây tính từ thư mục skill; chạy lệnh từ root project.

- Đọc [app/ocr.py](../../../app/ocr.py): `configure_tesseract`, `available_languages`, `ocr_image(Image) -> (text, confidence)`.
- Đọc [app/storage.py](../../../app/storage.py): `validate_image` kiểm tra nội dung tệp, giới hạn 15 MiB/20 triệu pixel, EXIF transpose và RGB; `store_original` lưu nguyên byte.
- Đọc [app/main.py](../../../app/main.py): OCR chạy qua `run_in_threadpool`; exception OCR được lưu thành bản ghi REVIEW. Không đổi nghiệp vụ Điều 1 để che lỗi OCR.
- Kiểm tra [requirements.txt](../../../requirements.txt) và [Dockerfile](../../../Dockerfile). Có Pillow/pytesseract và Tesseract vie/eng trong image Docker; chưa khai báo OpenCV hay PaddleOCR.
- Baseline hiện tại: grayscale, có điều kiện phóng 2x, autocontrast/contrast 1.3, OEM 1, PSM 6, timeout 50 giây; ưu tiên `vie+eng`, fallback `vie` nếu thiếu eng. Không mô tả fallback này thành chạy đủ hai ngôn ngữ.
- `image_to_data(Output.DICT)` có dữ liệu hình học trong lần OCR; hàm hiện chỉ trả text và confidence trung bình. Bounding boxes chưa được API lưu/trả đầy đủ. Chưa có ngưỡng confidence tự động đưa bản ghi sang REVIEW.

## Quy trình chẩn đoán và sửa

1. Xác nhận lỗi bằng ảnh gốc, raw OCR, bản chép đúng có đối chiếu và cấu hình runtime. Ghi phiên bản Tesseract, traineddata/langs, kích thước, định dạng, thời gian; không đưa dữ liệu cá nhân vào log công khai.
2. Kiểm tra hướng EXIF, chữ nhỏ, độ tương phản, thiếu sáng, nhiễu, blur, nghiêng, crop mất tiêu đề và bố cục nhiều cột. Đo trên bản sao; không xem DPI metadata là bằng chứng đủ về độ rõ chữ. Với OpenCV chưa cài, dùng Pillow cho kiểm tra cơ bản hoặc đề xuất dependency khi tác vụ thực sự cần.
3. Lưu một baseline từ pipeline đang có. Chỉ so sánh thêm các biến thể có lý do: giữ màu/grayscale, scale, denoise, adaptive threshold, deskew hoặc PSM thích hợp. Giữ cùng tập ảnh/ground truth và thay từng yếu tố để biết nguyên nhân.
4. Không tự động crop trước khi chứng minh vùng hợp lệ; crop phải giữ Điều 1 và bằng chứng ranh giới Điều 2/3. Deskew không được cắt mép chữ; ghi góc, padding và phép biến đổi để ánh xạ boxes về ảnh gốc.
5. Với boxes, kiểm tra `page_num/block_num/par_num/line_num/word_num`, `left/top/width/height`; bỏ token rỗng và confidence âm khi tính confidence. Gom từ theo dòng rồi sắp theo vị trí trong dòng; kiểm tra thứ tự block/dòng bằng ảnh overlay. Không sắp toàn bộ token theo y/x khi có nhiều cột. Code hiện nhóm block/paragraph/line, chưa bảo đảm mọi bố cục phức tạp.
6. Xem phân bố confidence theo token/dòng, đặc biệt tên, dấu tiếng Việt, ngày và tiêu đề điều. Confidence Tesseract không phải xác suất đúng và trung bình cao có thể che một trường sai; không chọn ngưỡng tùy tiện từ một ảnh.
7. Với vùng không đọc chắc: giữ raw text, báo vị trí/nguyên nhân và đề xuất OCR lại bằng bản sao tốt hơn hoặc kiểm tra thủ công. Không đoán ký tự/dấu, không dùng dữ liệu Điều 2/3 để sửa nội dung Điều 1. Kết quả không chắc chắn phải kèm cảnh báo REVIEW; nếu cần tích hợp cảnh báo vào pipeline, thực hiện trong phạm vi thay đổi được giao và kiểm thử luồng lưu hiện có.
8. Chỉ đưa preprocessing mới vào mặc định sau khi CER/WER và độ đúng từng trường cải thiện trên tập đại diện, không làm mất ranh giới điều, với chi phí RAM/thời gian chấp nhận được. Nếu không có ground truth, chỉ báo quan sát và đề xuất thử nghiệm; không tuyên bố cải thiện độ chính xác.

## Bảo toàn dữ liệu và tài nguyên

- Giữ ảnh gốc ngoài DB theo storage hiện có; mọi biến thể/overlay là artifact riêng, không ghi đè ảnh gốc hoặc thay SHA-256 bằng hash ảnh xử lý.
- Giữ contract của `ocr_image` và đường gọi FastAPI trừ khi nhiệm vụ bao gồm thay contract. Metadata thử nghiệm về boxes/config không được âm thầm biến thành tính năng API.
- Giữ giới hạn pixel sau resize, timeout, đóng tài nguyên ảnh/tệp tạm; không giữ đồng thời mọi biến thể độ phân giải cao. Đo peak RSS của Python và tiến trình Tesseract con, không chỉ bộ nhớ Python.
- Threadpool không phải hàng đợi có giới hạn tải. Khi được yêu cầu tối ưu concurrency, đo CPU/RAM và số OCR đồng thời trước khi tăng workers; không tự thêm queue/service.
- Chỉ benchmark Tesseract với PaddleOCR khi được yêu cầu; dùng cùng dữ liệu và điều kiện, không tự thay engine hoặc cài model lớn.

## Kiểm chứng và bàn giao

Chạy các lệnh phù hợp từ root sau khi dependency test đã sẵn sàng:

```powershell
python -m pytest -q tests/test_export_storage.py
python -m pytest -q tests/test_parser.py
```

Hai file trên là test ảnh/storage/Excel và parser; chúng chưa kiểm chứng engine OCR thực. Khi thay OCR, bổ sung test token order/boxes với fixture dữ liệu OCR, cùng test tích hợp Tesseract thật trên ảnh có ground truth, gồm ảnh rõ/mờ/nghiêng/nhiều dòng/có dấu và ảnh không hợp lệ. Không gọi mock là kết quả OCR thực.

Báo cáo ảnh/tập kiểm chứng, nguyên nhân, file sửa, cấu hình trước/sau, CER/WER, exact match các trường, latency/peak RAM, regression và phần chưa chạy. Nếu thiếu Tesseract, traineddata hoặc ground truth, nêu rõ; REVIEW và đề xuất OCR lại thay cho kết luận chắc chắn.
