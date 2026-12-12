# Loại tài liệu "Kiêm nhiệm" — v0.6.0 (đã triển khai 2026-12-10)

Trạng thái: **DEPLOYED v0.6.0**. Người dùng duyệt nhãn và thiết kế ngày 2026-12-10. Khảo sát ngày
2026-12-10 trên 5 ảnh `Data/Kiem_nhiem_1..5.jpg`. Không chứa dữ liệu nhân sự;
nhãn chi tiết ở `.cache/v060-kiemnhiem/labels.draft.private.json` (private).

## 1. Khảo sát ảnh

- 5 tệp JPEG đọc được, 1844×~2600, không EXIF xoay, không nghiêng rõ, cùng mẫu
  in, nền có watermark logo nhạt (giống Bổ nhiệm). Không trùng SHA-256 với ảnh cũ.
- Tiêu đề: "QUYẾT ĐỊNH / Về việc kiêm nhiệm công tác đối với ông …".
- Điều 1 (cả 5 ảnh cùng khuôn):
  "Ông <HỌ TÊN>, sinh ngày <dd/mm/yyyy>, là <CHỨC VỤ HIỆN TẠI> tại công trình
  <CÔNG TRÌNH HIỆN TẠI>, nay kiêm <CHỨC VỤ KIÊM NHIỆM> tại công trình
  <CÔNG TRÌNH KIÊM NHIỆM> kể từ ngày <dd/mm/yyyy>."  Tiếp theo: "SĐT: …",
  "Email: …".
- Điều 2: nhận nhiệm vụ từ Giám đốc Dự án công trình kiêm nhiệm; hưởng nguyên
  lương. Điều 3: thi hành. Họ tên lặp lại ở tiêu đề, Điều 1, Điều 2 (2 lần), Điều 3.
- Số quyết định và ngày ký ở đầu trang **viết tay** (mực xanh).
- Một ảnh có 4 công trình hiện tại trong một câu (liệt kê bằng dấu phẩy và "và").
- Một ảnh có ngày ký khác ngày hiệu lực (04/12 vs 05/12) → không áp dụng quy tắc
  NGÀY KÝ = NGÀY HIỆU LỰC của Bổ nhiệm.
- Không có cấp bậc.

## 2. Khác biệt với Bổ nhiệm / Điều chuyển

| | Bổ nhiệm | Điều chuyển | Kiêm nhiệm |
|---|---|---|---|
| Tiêu đề | "Về việc bổ nhiệm" | "Về việc điều chuyển công tác" | "Về việc kiêm nhiệm công tác" |
| Động từ Điều 1 | "Bổ nhiệm ông …, nay giữ chức vụ" | "Điều chuyển … nay đến làm" | "Ông …, là …, nay kiêm …" |
| Chức vụ | cũ → mới (thay thế) | một chức vụ | hiện tại **giữ nguyên** + kiêm nhiệm (song song) |
| Công trình | không | hiện tại → điều chuyển | hiện tại + kiêm nhiệm (song song) |
| Cấp bậc | có (Điều 1) | không | không |

## 3. Baseline v0.5.9 (image production, Linux, không mạng)

- 5/5 ảnh: `UNKNOWN`, `REVIEW`, lý do `insufficient_document_evidence`, 0 trường.
  Không nhầm sang Bổ nhiệm/Điều chuyển. 2,3–3,4 s/ảnh, peak RSS 83 MiB.
- Raw OCR so với nhãn sơ bộ: họ tên 5/5 và chức vụ (hiện tại, kiêm nhiệm) 5/5
  đúng nguyên văn; SĐT 4/5 (1 ảnh đọc "§" thay chữ số); tên công trình 1/10
  đúng nguyên văn — dấu gạch "–" đọc thành "-"/"—" ở hầu hết, và mất dấu thật
  ở 5 tên ("Đà Năng", "Da Nẵng", "Nha tư Da Nang", "Hon Thơm").

## 4. Đề xuất

- Type nội bộ `CONCURRENT_APPOINTMENT_DECISION` (31 ký tự, vừa VARCHAR(32)),
  hiển thị "Kiêm nhiệm". Phân loại: tiêu đề "về việc kiêm nhiệm" **và** Điều 1
  có "nay kiêm"; thiếu một trong hai hoặc lẫn tín hiệu Bổ nhiệm → UNKNOWN/REVIEW.
- Trường: `ho_ten`, `chuc_vu` (chức vụ hiện tại), `cong_trinh_hien_tai`,
  `chuc_vu_kiem_nhiem`, `cong_trinh_kiem_nhiem`, `ngay_hieu_luc`,
  `so_dien_thoai`. Không lưu ngày ký (viết tay, không xuất Excel).
- Lưu trữ: migration 7 bổ sung 2 cột nullable `chuc_vu_kiem_nhiem VARCHAR(250)`,
  `cong_trinh_kiem_nhiem TEXT` (expand-only, không backfill, không đổi type hồ
  sơ cũ). Bản v0.5.9 vẫn chạy được trên DB đã migrate (bỏ qua cột mới; hồ sơ
  Kiêm nhiệm hiển thị như chưa xác định) → rollback app-only khả thi; kiểm
  chứng bằng restore PG17 + boot rollback như các lần trước.
- Sheet Excel thứ 4 `Kiêm nhiệm`, thêm vào **cuối** (giữ thứ tự 3 sheet cũ):
  STT · HỌ TÊN · CHỨC VỤ HIỆN TẠI · CÔNG TRÌNH HIỆN TẠI · CHỨC VỤ KIÊM NHIỆM ·
  CÔNG TRÌNH KIÊM NHIỆM · NGÀY HIỆU LỰC · SỐ ĐIỆN THOẠI (8 cột). Ngày là ngày
  Excel `dd/mm/yyyy`; SĐT dạng text giữ số 0; trường trống để ô rỗng.
- Điều kiện xuất: SUCCESS/VERIFIED, đủ họ tên, chức vụ hiện tại, chức vụ kiêm
  nhiệm, công trình kiêm nhiệm, ngày hiệu lực.
- Đề xuất an toàn: extractor Kiêm nhiệm **luôn REVIEW** (không SUCCESS tự động)
  vì tên công trình mất dấu ở 4/5 ảnh mẫu; hồ sơ chỉ vào Excel sau khi người
  duyệt bấm Lưu (VERIFIED).
- Kiểm tra nhất quán họ tên v0.5.9 dùng lại (tên lặp 5 lần), đo riêng trên 5 ảnh.

## 5. Kết quả sau triển khai (image Linux v0.6.0)

- Phân loại 5/5 Kiêm nhiệm (cần cả tiêu đề và "nay kiêm"; một tín hiệu → UNKNOWN).
- Trích xuất trên 5 ảnh: họ tên 5/5, chức vụ hiện tại 5/5, chức vụ kiêm nhiệm 5/5,
  ngày hiệu lực 5/5, SĐT 4/4 đọc được (1 ảnh "§" → trống + cảnh báo). Công trình
  hiện tại: 3/5 chỉ khác dấu gạch, 2/5 mất dấu; công trình kiêm nhiệm: 2/5 chỉ
  khác dấu gạch, 3/5 mất dấu. Tất cả REVIEW; người duyệt sửa rồi Lưu.
- Kiểm tra nhất quán họ tên v0.5.9 chạy trên Kiêm nhiệm: không kích hoạt trên 5
  ảnh (tên Điều 1 đúng và là đa số).
- Regression: Bổ nhiệm + Điều chuyển (9 ảnh) giống hệt v0.5.9; NV mới 6 poster
  giống hệt. Thời gian trung vị 2,37 → 2,14 s (nhiễu), RAM 83–85 MiB không đổi.

## 6. v0.6.1 (2026-12-11)

- Thêm Email (trường thứ 8, cột EMAIL thứ 9 trong sheet Kiêm nhiệm). Nhãn email:
  ảnh 1 do người dùng cung cấp; ảnh 2–5 đọc từ ảnh gốc (ảnh 3 in "hannv").
  Ground truth người dùng gửi ghi "Anh Dương" nhưng ảnh gốc in "Ánh Dương" — chấm
  theo ảnh.
- Classifier: tiêu đề là bằng chứng chính; "nay kiêm" bổ sung. Tải lại ảnh của
  hồ sơ UNKNOWN cũ → phân loại lại tại chỗ.
- Kết quả (image Linux v0.6.1, 5 ảnh): họ tên, 2 chức vụ, ngày hiệu lực, Email 5/5;
  SĐT 4/5 (1 trống + cảnh báo); công trình hiện tại 3 chỉ khác dấu gạch + 2 mất
  dấu; công trình kiêm nhiệm 2 chỉ khác dấu gạch + 3 mất dấu — vẫn cần người duyệt.
