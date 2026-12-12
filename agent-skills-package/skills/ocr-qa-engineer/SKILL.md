---
name: ocr-qa-engineer
description: Thiết kế và chạy pytest unit, regression, tích hợp và benchmark cho OCR, parser Điều 1, storage, PostgreSQL hoặc Excel của project OCR Quyết định. Dùng khi đánh giá chất lượng hay kiểm chứng thay đổi các tầng này; không tải cho mọi tác vụ hoặc coi mock là kiểm thử hệ thống thật.
---

# QA cho OCR và Document AI

## Lập phạm vi từ code thật

- Đọc [tests/test_parser.py](../../../tests/test_parser.py): hiện 8 test parser văn bản; [tests/test_export_storage.py](../../../tests/test_export_storage.py): hiện 4 test XLSX/ảnh. Đếm lại khi code thay đổi.
- Đối chiếu module thực: [app/ocr.py](../../../app/ocr.py), [app/parser.py](../../../app/parser.py), [app/storage.py](../../../app/storage.py), [app/db.py](../../../app/db.py), [app/main.py](../../../app/main.py), [app/excel.py](../../../app/excel.py).
- Kiểm tra [requirements-dev.txt](../../../requirements-dev.txt) và [requirements.txt](../../../requirements.txt). pytest/httpx được khai báo; không giả định interpreter đang dùng đã cài đủ, có Tesseract/vie+eng, hoặc PostgreSQL đang chạy.
- [samples/quyet_dinh_demo.png](../../../samples/quyet_dinh_demo.png) và [samples/excel_mau.xlsx](../../../samples/excel_mau.xlsx) tồn tại; chưa thấy bộ ground truth có nhãn để tính accuracy. Không mặc định ảnh demo có nhãn đúng hoặc suy nhãn từ output engine.
- Chưa có test engine OCR thật, integration PostgreSQL hay Alembic migration trong hai file Python hiện có. Frontend TSV nằm ở [static/app.js](../../../static/app.js); không gọi test Excel Python là test clipboard trình duyệt.

## Chọn tests theo thay đổi

| Thay đổi | Kiểm tra cần thiết |
|---|---|
| OCR/preprocessing | Validation ảnh, thứ tự token/dòng/boxes, lỗi/timeout, Tesseract thật với nhãn, CER/WER và KIE trước-sau. |
| Parser/rule | `tests/test_parser.py`, expected theo 6 trường/vùng Điều 1/REVIEW, negative cases và null/legacy contract. |
| Storage | `tests/test_export_storage.py`, byte/hash ảnh gốc, EXIF/format/limits, write fail, traversal, concurrent duplicate và đối soát DB/file. |
| Database/API | PostgreSQL cô lập thật: insert/update/duplicate/rollback/disconnect, trả ảnh theo ID, API validation và transaction/file consistency. |
| Migration | Chỉ khi có Alembic/revisions được triển khai: upgrade DB rỗng và bản sao có dữ liệu, bảo toàn bản ghi/hash/JSONB/ảnh và kế hoạch phục hồi. |
| Excel/TSV | Python XLSX 7 cột đúng thứ tự, dữ liệu text an toàn; TSV/clipboard phải chạy frontend trong trình duyệt, giữ cột rỗng và delimiters. |

Chạy từ root bằng đúng interpreter của môi trường project:

```powershell
python -m pytest -q tests/test_parser.py
python -m pytest -q tests/test_export_storage.py
python -m pytest -q
```

Khi thiếu dependencies, có thể chuẩn bị môi trường test bằng requirements-dev trong phạm vi cho phép; không sửa môi trường sản xuất hoặc chạy pip vào interpreter khác rồi báo test đã đạt. Không bịa tên module test chưa tồn tại; tạo test mới khi nhiệm vụ gồm implementation/testing.

## Ma trận regression tối thiểu theo tầng liên quan

- OCR: ảnh rõ, mờ, nghiêng, thiếu sáng/nhiễu, nhiều dòng/cột, dấu tiếng Việt, độ phân giải thấp; tệp rỗng/giả ảnh/hỏng/quá 15 MiB/quá 20 triệu pixel. Biến đổi ảnh fixture trên bản sao, ghi tham số và seed; giữ ảnh/nhãn gốc.
- KIE: đủ Điều 1/2/3; thiếu 2 nhưng còn 3; chỉ 1; không thấy 1; nhầm 1/I/l và dẫn chiếu Điều 1; không lấy dữ liệu từ Điều 2/3; ngày sinh khác ngày chuyển; ngày không hợp lệ; thiếu điện thoại; chức vụ nơi cũ/mới khác; tên công trình dài nhiều dòng; Unicode tổ hợp; nhiều người/ngày mâu thuẫn.
- PostgreSQL: insert → đọc → PATCH → đọc lại; duplicate SHA-256 tuần tự/đồng thời; constraint fail/rollback; mất kết nối trước và trong commit; commit xong refresh lỗi; lỗi lưu ảnh/DB ở từng bước; UUID không tồn tại; ảnh mất hoặc path ngoài storage. Kiểm tra không xóa ảnh đang được bản ghi khác sử dụng.
- Excel: đúng 7 cột STT, HỌ TÊN, CHỨC VỤ, SỐ ĐIỆN THOẠI, CÔNG TRÌNH HIỆN TẠI, CÔNG TRÌNH ĐIỀU CHUYỂN, NGÀY ĐIỀU CHUYỂN; điện thoại dạng text giữ số 0; hiển thị dd/mm/yyyy; XML escaping và không biến dữ liệu thành công thức.
- TSV: đúng 7 ô mỗi dòng, tab giữa cột và xuống dòng giữa bản ghi; loại tab/newline bên trong giá trị; ô thiếu vẫn giữ vị trí; không sinh tên/điện thoại/công trình khi OCR thiếu trường. Kiểm tra đường copy bị từ chối và fallback nếu frontend có.

## Tách unit, tích hợp và benchmark

- Unit: có thể fake token dict của Tesseract và các failure path; kiểm tra transformation/orchestration, không tính accuracy engine từ mock.
- Integration OCR: chạy Tesseract thực, ghi executable/version/languages/config; thiếu engine hoặc traineddata phải skip có lý do hoặc fail theo chính sách CI, không pass giả.
- Integration DB: dùng PostgreSQL test riêng qua DATABASE_URL và STORAGE_DIR tạm, cấu hình trước khi import app.db vì engine tạo lúc import; FastAPI lifespan hiện gọi create_all. Không khởi động app trỏ DB người dùng để “thử nhanh”.
- Fixture DB phải kiểm tra rõ đích test, cô lập dữ liệu và teardown đúng dữ liệu test. Không DROP/TRUNCATE DB hiện hữu hoặc xóa volume. SQLite/mocks không thay thế JSONB/UUID/constraints/concurrency của PostgreSQL.
- Với request nhiều session/commit, transaction fixture ở một connection không tự cô lập mọi session của app; thiết kế override SessionLocal/engine hoặc DB test riêng có kiểm chứng.
- Alembic hiện chưa có; đánh dấu test migration chưa áp dụng và mô tả điều kiện triển khai, không tạo kết quả migration giả.
- Chỉ chạy benchmark khi có tác vụ/dataset phù hợp; không tải/công khai dữ liệu nhân sự hoặc gọi dịch vụ OCR ngoài khi chưa được phép.

## Đo chất lượng có định nghĩa

1. Chốt dataset/version/hash, ground truth đã duyệt, tập hiệu chỉnh riêng với tập đánh giá, cách xử lý Unicode NFC/khoảng trắng/dấu câu trước khi đo. Không bỏ dấu để che lỗi tiếng Việt; không chỉnh nhãn theo output đang chấm.
2. CER = (substitutions + deletions + insertions) / số ký tự reference theo Levenshtein. Nêu dùng Unicode code points hay grapheme; giữ nhất quán. Mẫu reference rỗng báo riêng, không chia 0 hoặc tùy tiện gán điểm tốt.
3. WER cùng công thức trên tokens; nêu tokenization. Tách theo whitespace tiếng Việt thường là token âm tiết, không gọi đó là phân đoạn từ ngôn ngữ học hoàn chỉnh.
4. Field-level exact match: số trường dự đoán đúng / số trường được gán nhãn có thể đánh giá, báo theo từng field và toàn tài liệu. Tách độ đúng khi field có giá trị và độ đúng null; legacy `''` chỉ chuẩn hóa thành null theo quy ước chấm đã công bố, không sửa dữ liệu ứng dụng.
5. Precision/Recall/F1 chỉ khi có nhãn phù hợp. Với trích xuất field-value: đúng giá trị là TP; giá trị sai là FP và FN; dự đoán dư là FP; bỏ sót giá trị có thật là FN; null-null không tăng TP. Nêu micro/macro và xử lý mẫu không đủ mẫu số là N/A.
6. Đo riêng độ đúng vùng Điều 1, tỷ lệ REVIEW và lỗi “lấy trường từ Điều 2/3”; confidence engine không phải accuracy, tỷ lệ SUCCESS không phải exact match.
7. Latency dùng đồng hồ monotonic/perf_counter, ghi preprocessing/OCR/KIE/storage/DB và end-to-end, số ảnh, warmup/cold-start, median/p95, phần cứng và concurrency. Peak RAM đo RSS Python cùng tiến trình Tesseract/Paddle con với phương pháp/lấy mẫu rõ; tracemalloc không phản ánh RAM native/subprocess. psutil chưa được khai báo: chỉ dùng nếu được bổ sung phù hợp hoặc công cụ hệ điều hành.
8. So sánh trước/sau trên cùng tập và cấu hình, báo cải thiện lẫn regression, cỡ mẫu và giới hạn. Không có ground truth thì không tuyên bố độ chính xác/CER/WER; chỉ báo tính năng, thời gian hoặc nhận xét chưa gán nhãn.

## Báo cáo kết quả

Ghi file thay đổi, lệnh/interpreter/runtime, số pass/fail/skip, tầng unit hay tích hợp thực, dataset/metrics trước-sau, regression và phần chưa kiểm chứng. Lưu ca gây lỗi tối thiểu đã ẩn danh để tái hiện. Không sửa expected chỉ để test xanh, không loại ca xấu khỏi benchmark mà không công bố.
