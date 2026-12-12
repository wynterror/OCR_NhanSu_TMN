---
name: decision-kie-engineer
description: Sửa và đánh giá parser KIE chỉ lấy Điều 1 của Quyết định điều chuyển, gồm ranh giới điều, họ tên, chức vụ, điện thoại, công trình và ngày hiệu lực. Dùng cho regex/context matching và regression parser; không dùng để sửa OCR engine, frontend hay schema khi không liên quan.
---

# KIE Quyết định: chỉ Điều 1

## Xác nhận contract trước khi sửa

- Đọc [app/parser.py](../../../app/parser.py): `ARTICLE_HEADING`, `isolate_article_1`, `extract_article_1`, `ParseOutput`; [tests/test_parser.py](../../../tests/test_parser.py) là regression hiện có.
- Kiểm tra [app/main.py](../../../app/main.py), [app/db.py](../../../app/db.py) và [app/excel.py](../../../app/excel.py) để biết chuyển đổi parser → API → DB → Excel.
- Có 6 trường KIE dưới đây; STT do xuất bảng tạo, không phải trường OCR. Giữ `raw_text` và `article1_text` để đối chiếu; văn bản đã compact khoảng trắng không thay thế raw OCR.
- Hiện parser dùng `''` cho trường thiếu, cột text DB NOT NULL và request PATCH nhận string; ngày DB có thể NULL. Yêu cầu ngữ nghĩa của KIE là trường không xuất hiện trả JSON `null`. Ghi rõ chênh lệch này: khi chỉ phân tích/báo cáo hoặc tạo expected semantic output, dùng null; khi sửa parser, thiết kế adapter tương thích và test xuyên API/DB/Excel, không âm thầm đổi schema hay làm vỡ caller. Đánh giá riêng sentinel legacy và contract đích, không tuyên bố code hiện đã trả null.

## Cô lập vùng nguồn trước mọi regex trường

1. Định vị tiêu đề bắt đầu Điều 1 bằng dấu hiệu tiêu đề có ngữ cảnh, không coi một câu dẫn chiếu “theo Điều 1” là tiêu đề. Kiểm tra dấu câu, xuống dòng, `Điều/Dieu` và nhầm `1/I/l`; không nới regex đến mức mọi chữ I thành Điều 1.
2. Kết thúc trước tiêu đề Điều 2 đầu tiên phía sau. Nếu thiếu Điều 2, tìm Điều 3; nếu không có cả hai, chỉ xét phần còn lại trong ảnh/raw OCR và cảnh báo có thể bị cắt/sót tiêu đề. Ảnh đơn hiện tại không cung cấp bằng chứng rằng phần bị thiếu chắc chắn là hết Điều 1.
3. Thiếu/không chắc ranh giới Điều 2 phải REVIEW, kể cả thấy Điều 3. Hiện `isolate_article_1` chấp nhận Điều 3 thay Điều 2 mà không cảnh báo; xem đây là khoảng trống cần regression khi được giao sửa, không là đảm bảo đã có.
4. Không thấy Điều 1: trả các trường không biết và REVIEW; không parse toàn văn để cứu kết quả. Có nhiều tiêu đề, nhiều người hoặc nhiều phương án điều chuyển: cảnh báo nhập nhằng; không gộp các người vào một bản ghi.
5. Cắt vùng Điều 1 xong mới chạy từng extractor. Bổ sung test “nhiễm”: thay mọi tên/điện thoại/ngày ở Điều 2/3 và chứng minh 6 trường Điều 1 không đổi.

## Đánh giá từng trường bằng bằng chứng nguồn

| Trường | Ngữ cảnh hợp lệ và điều cần tránh |
|---|---|
| `ho_ten` | Cụm người được điều chuyển sau “đối với ông/bà/đồng chí”; chặn trước mệnh đề ngày sinh/chức vụ. Không lấy tên người ký. |
| `chuc_vu` | Ưu tiên chức vụ nơi đến được nói rõ sau “nay đến làm/chuyển đến công tác”; kiểm tra khác chức vụ cũ. Không suy ra chức vụ mới từ chức vụ cũ khi văn bản không nói rõ. |
| `so_dien_thoai` | Chỉ lấy số trong Điều 1 khi có bằng chứng là điện thoại; giữ số 0 đầu, kiểm tra ngữ cảnh và định dạng. Không diễn giải ngày sinh/số quyết định thành điện thoại. |
| `cong_trinh_hien_tai` | Cụm công trình/dự án trước mốc chuyển đến; giữ đầy đủ tên dài, dấu tiếng Việt và năm thuộc tên. |
| `cong_trinh_dieu_chuyen` | Cụm nơi đến sau mốc chuyển, chặn trước mệnh đề hiệu lực; không nuốt ngày hoặc mệnh đề tiếp theo vào tên. |
| `ngay_dieu_chuyen` | Sau “kể từ ngày”, “từ ngày”, “có hiệu lực từ ngày”, gắn với hành động điều chuyển. Loại ngày sinh/ngày ký; kiểm tra lịch thực và chuẩn hóa YYYY-MM-DD. |

- Ưu tiên regex có biên và context matching. Viết ca test cho “điều chuyển”, “nay đến làm”, “chuyển đến công tác”, “kể từ ngày”; không khẳng định mọi biến thể đã được hỗ trợ.
- So khớp có thể bỏ dấu ở bản sao để nhận mốc; giá trị trả về phải giữ dấu nguồn. Nếu chuẩn hóa Unicode/NFC hoặc compact text, kiểm tra offset/span tương ứng; không dùng offset chuỗi đã rút ngắn để cắt chuỗi gốc.
- Không tự đoán tên, dấu, điện thoại, công trình hoặc ngày. Trường không có là null ở contract ngữ nghĩa. Thiếu điện thoại là dữ liệu thiếu hợp lệ, không bắt buộc làm cả bản ghi lỗi; thiếu trường bắt buộc hoặc mâu thuẫn/ranh giới chưa rõ phải REVIEW.
- Với hành vi hiện đang fallback chức vụ cũ, regex tham lam hoặc offset ngày lệch sau chuẩn hóa, viết regression chứng minh trước khi sửa; không coi đó là quy tắc nghiệp vụ đúng chỉ vì code đang làm vậy.
- Không để parser tự gán VERIFIED. Hiện VERIFIED chỉ được API gán sau người dùng lưu chỉnh sửa đủ các trường bắt buộc.

## Ca chuẩn để đối chiếu

Nguồn: “Điều 1. Điều chuyển vị trí công tác đối với ông Phan Huỳnh Quang, sinh ngày 07/12/1993, là Chỉ huy phó tại công trình Chung cư Ánh Dương Đà Nẵng – 2025, nay đến làm Chỉ huy phó tại công trình Khu hỗn hợp thương mại và dịch vụ Bãi Đất Đỏ kể từ ngày 23/11/2026.”

Expected semantic fields:

```json
{
  "ho_ten": "Phan Huỳnh Quang",
  "chuc_vu": "Chỉ huy phó",
  "so_dien_thoai": null,
  "cong_trinh_hien_tai": "Chung cư Ánh Dương Đà Nẵng – 2025",
  "cong_trinh_dieu_chuyen": "Khu hỗn hợp thương mại và dịch vụ Bãi Đất Đỏ",
  "ngay_dieu_chuyen": "2026-11-23"
}
```

Nguồn này không có Điều 2 nên trạng thái phải REVIEW dù các trường có thể lấy được. Không đổi expected ngày thành ngày sinh 07/12/1993.

## Quy trình sửa và regression

1. Tái hiện bằng raw text tối thiểu, expected vùng Điều 1 và bảng `field / source span / expected / actual / nguyên nhân / cảnh báo`.
2. Test trước các biến thể và ca âm; sửa hẹp trong điểm cô lập hoặc extractor gây lỗi. Không mở rộng phạm vi sang OCR/DB khi chưa cần.
3. Chạy từ root, trong môi trường đã cài test dependencies:

```powershell
python -m pytest -q tests/test_parser.py
python -m pytest -q tests/test_export_storage.py
```

4. Bao phủ đủ Điều 1/2/3; chỉ 1+3; chỉ 1; thiếu 1; tiêu đề méo; dẫn chiếu không phải tiêu đề; ngày sinh khác ngày chuyển; ngày sai; thiếu điện thoại; chức vụ cũ/mới khác; tên công trình nhiều dòng; Unicode tổ hợp; nhiều người. Dùng test hiện có làm baseline và thêm ca còn thiếu khi tác vụ yêu cầu.
5. Báo exact match theo từng trường, độ đúng ranh giới và REVIEW, lỗi mới/cũ, contract null/legacy và tests chưa chạy. Không công bố accuracy trên tập chưa gán nhãn.
