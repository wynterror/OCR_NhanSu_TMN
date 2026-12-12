# Kế hoạch tối ưu — sau v0.5.3 (2026-12-09)

Tài liệu này là **plan**, chưa có thay đổi code. Số liệu bên dưới lấy chỉ-đọc từ
LAN `192.168.2.188:8001` (v0.5.3) ngày 2026-12-09: `GET /api/documents` và
`GET /api/export.xlsx`. Chỉ đếm trạng thái, không ghi dữ liệu nhân sự.

## 0. Chẩn đoán lỗi "xuất Excel không thấy dữ liệu" (đã kiểm chứng)

File tải về **không hỏng** (openpyxl đọc được 3 sheet). Có hai nguyên nhân cộng lại:

| Sheet | Hồ sơ active | Được xuất | Lý do |
|---|---|---|---|
| Bổ nhiệm (sheet 1, mở mặc định) | 6 | **0** | cả 6 ở `status=REVIEW` |
| Điều chuyển (sheet 2) | 18 | **18** | dữ liệu có, nhưng nằm ở tab thứ 2 |
| Nhân viên mới (sheet 3) | 18 | **0** | không hồ sơ nào `grade_status=CONFIRMED` (16 còn `status=REVIEW`) |

1. Excel mở vào sheet đầu tiên "Bổ nhiệm" — trống — nên người dùng tưởng file rỗng.
2. `build_workspace_xlsx` (`app/excel.py`) và `export_xlsx` (`app/main.py`) **lọc im lặng**
   hồ sơ chưa duyệt; UI không báo bao nhiêu hồ sơ bị loại và vì sao.
   Với Nhân viên mới, nút "Xác nhận cấp bậc" là nút thắt: 0/18 đã xác nhận.

## Giai đoạn 1 — Sửa xuất Excel (ưu tiên cao, ~1 ngày)

- [x] Đặt `activeTab` vào sheet đầu tiên có dữ liệu. **Giữ thứ tự sheet**, vì nhiều script
      nghiệm thu (`accept_deployment.py`, `audit_workspace.py`…) kiểm tra đúng thứ tự 3 sheet.
- [~] Không ghi chú vào sheet: script nghiệm thu yêu cầu `max_row == 1` khi sheet trống. Thay bằng tóm tắt trên UI.
- [ ] (Hoãn — cùng lý do 3 sheet) Thêm sheet thứ 4 **"Chờ duyệt"**: loại, họ tên, trường còn thiếu, lý do bị loại
      (OCR_REVIEW / GRADE_REVIEW / CLASSIFICATION_REVIEW). 3 sheet chính giữ nguyên chuẩn.
      *(Cần bạn quyết: thêm sheet này hay chỉ báo trên UI.)*
- [x] Endpoint `GET /api/export/summary` trả số được xuất / bị loại theo loại.
- [x] Frontend: nút Xuất dùng `fetch` + Blob (có spinner, báo lỗi), trước khi tải hiện
      "Sẽ xuất 18 điều chuyển · 0 nhân viên mới · 0 bổ nhiệm — 33 hồ sơ chờ duyệt [Xem]".
- [x] **Xác nhận cấp bậc hàng loạt** cho Nhân viên mới: chọn nhiều hồ sơ có gợi ý cấp bậc
      → một lần bấm xác nhận (vẫn là thao tác người dùng, không tự suy đoán; ghi audit
      `DocumentGradeEvent` như hiện tại).

## Giai đoạn 2 — UI/UX mượt hơn (~3–4 ngày)

- [x] Hàng đợi **"Cần duyệt"** riêng với bộ đếm theo loại; điều hướng bàn phím
      (Enter xác nhận, J/K hồ sơ kế/trước), tự chuyển sang hồ sơ tiếp theo sau khi lưu.
- [ ] Màn duyệt song song: ảnh gốc zoom/pan bên trái, form bên phải; bấm vào trường
      → tô sáng vùng ảnh (dữ liệu `field_boxes` đã có trong `employee_information`).
- [x] (một phần: trống/OCR chưa chắc) Đánh dấu trường theo độ tin cậy (xanh/vàng/đỏ) thay vì danh sách cảnh báo chung.
- [ ] Toast thống nhất cho lưu/xóa/xuất; skeleton khi tải lịch sử; giữ vị trí cuộn.
- [ ] (Hoãn — rủi ro cao, ít giá trị người dùng) Tách `static/app.js` (1814 dòng) thành ES modules không cần build:
      `api.js`, `upload-queue.js`, `review.js`, `history.js`, `export.js`.
      Giữ `tests/frontend.test.cjs` xanh sau mỗi bước tách.
- [x] (đã có phân trang 50 dòng từ trước) Lịch sử: phân trang/cuộn vô hạn thay cho `limit=200` cố định.

## Giai đoạn 3 — Backend nhẹ và ổn định hơn (~2–3 ngày)

- [x] **Cache `available_languages()`**: hiện mỗi lần OCR gọi `tesseract --list-langs`
      (spawn thêm một process). `functools.lru_cache` + làm mới ở `/api/health`.
- [x] OCR concurrency: `OCR_SLOTS.acquire(timeout=3)` trả 503 khi lô 20 ảnh dồn tới.
      Đổi sang hàng chờ có giới hạn (chờ đến ~60 s, báo vị trí qua `/api/uploads/{id}`
      đã có) để không phải retry phía client.
- [x] Tách payload: `/api/documents` hiện trả `raw_text`, `article1_text`, `ocr_json`
      cho tới 200 hồ sơ. Danh sách chỉ trả cột hiển thị; chi tiết lấy qua
      `/api/documents/{id}`. Giảm dung lượng JSON và thời gian render.
- [x] Export dùng mapper nhẹ (chỉ cột cần), không qua `as_record` đầy đủ.
- [x] Tìm kiếm không dấu: làm bằng `translate()` sẵn có, **không cần extension/migration**.
      Chưa có index trigram (chưa cần với vài trăm hồ sơ; xem lại khi dữ liệu lớn).

## Giai đoạn 4 — Thuật toán OCR/KIE tốt hơn (~1–2 tuần, đo trước khi đổi)

Số liệu hiện tại (31 hồ sơ có metrics): OCR median 0,96 s (max 2,5 s), tổng median
1,7 s (max 3,2 s), `ocr_passes` median 3 (max 7). Cảnh báo phổ biến: đối chiếu họ tên (14),
chức vụ (14), ngày ký viết tay (6).

- [ ] **Tập gold trước**: gán nhãn ảnh mẫu ngoài DB, đo accuracy từng trường theo loại
      (mở rộng `scripts/benchmark_employee_roi.py`). Mọi thay đổi dưới đây phải tăng chỉ số.
- [ ] Từ điển gợi ý từ hồ sơ **đã xác nhận** (chức vụ, công trình): so khớp gần đúng
      (stdlib `difflib`, không thêm dependency) → hiển thị "Có phải: …?" để người dùng
      chọn; không tự thay giá trị.
- [ ] Tesseract `--user-words` / `--user-patterns` cho chức vụ, tiền tố "Công trình",
      định dạng ngày/số điện thoại.
- [ ] Tiền xử lý có điều kiện (deskew, adaptive threshold) chỉ cho ảnh có confidence thấp,
      thử A/B trên tập gold; giảm số pass OCR khi pass đầu đã đủ tin cậy.
- [ ] Độ tin cậy theo trường (trung bình confidence các từ trong span) thay cho
      confidence toàn trang, để UI tô màu đúng trường cần xem.

### Loại tài liệu mới: Kiêm nhiệm (v0.6.0, 2026-12-10)

- Không đổi thuật toán OCR. Extractor mới cho Kiêm nhiệm; số đo trong
  `docs/KIEM_NHIEM_DESIGN.md`. Tên công trình mất dấu ở 3/5–2/5 ảnh → luôn REVIEW.
- Ý tưởng kế tiếp (chưa làm, cần đo): đối chiếu tên công trình kiêm nhiệm với lần
  lặp ở Điều 2 giống cơ chế nhất quán họ tên.

### Ngoại lệ có đo đạc: họ tên Điều 1 Bổ nhiệm (v0.5.9, 2026-12-10)

- Nhãn độc lập: `bo_nhiem_1`, `bo_nhiem_2` (v0.5.0), ca báo lỗi (người dùng xác
  nhận + đối chiếu crop Điều 1), `prod_80a63959` cùng người với nhãn `bo_nhiem_2`.
  Dev = `bo_nhiem_1` + ca báo lỗi; holdout = `bo_nhiem_2` + `prod_80a63959`.
  Điều chuyển `anh.jpg` và 6 poster NV mới dùng làm regression.
- Probe 32 biến thể/ảnh trên vùng tên Điều 1: biến thể đơn lẻ dao động mạnh →
  không chọn một biến thể. Luật: chỉ kích hoạt khi Điều 1 là thiểu số so với
  đa số tuyệt đối trong văn bản; bộ 3 biến thể chọn chỉ theo dev (rẻ nhất).
  Mô phỏng 4.960 bộ: 165 bộ tối ưu dev, holdout 0 tên sai/0 tự chấp nhận sai ở
  mọi bộ.
- Image Linux thật trước → sau (9 ảnh): tên Bổ nhiệm có nhãn 3/4 → 4/4; tự chấp
  nhận sai 1 → 0; REVIEW thêm 1 (chính ca sửa); 4 hồ sơ không nhãn giữ nguyên;
  các trường khác giống hệt; Điều chuyển đúng như cũ; NV mới giữ nguyên
  (họ tên 3/6, chức vụ 6/6, ngày 6/6). Trung vị 2,08 → 2,14 s/ảnh (nhiễu), p95
  2,86 → 2,42 s, peak RSS 85 MiB như cũ.
- Giới hạn: tập rất nhỏ; một hồ sơ không nhãn có Điều 1 confidence thấp và hòa
  2–2 giữa hai cách viết, không kích hoạt (giữ như v0.5.8), cần người duyệt xem.
- Phần còn lại của giai đoạn 4 vẫn chờ 20–30 ảnh gán nhãn độc lập.

### Trạng thái giai đoạn 4: NO ALGORITHM CHANGE — INSUFFICIENT MEASURED IMPROVEMENT

- Không đổi OCR/KIE. Bước phát triển OCR tiếp theo chỉ làm khi có thêm 20–30 ảnh
  được gán nhãn độc lập, gồm cả Điều chuyển, Nhân viên mới và Bổ nhiệm.
- v0.5.8 (đã triển khai 2026-12-10): Ngày ký không còn bắt buộc; Excel dùng Ngày hiệu lực
  khi không đọc được ngày ký; khung ảnh giữ để tham khảo.
- Đã làm thay thế (hỗ trợ người duyệt, v0.5.7 đã triển khai 2026-12-10): khung đối
  chiếu Ngày ký trong form Bổ nhiệm — xem `docs/CHANGELOG.md`. Nghiệm thu stack
  riêng Edge/Chrome PASS trên 2 ảnh có nhãn; Ngày ký vẫn nhập tay.

### Kết quả đo 2026-12-09 (chưa đổi code thuật toán)

Đo trên image production v0.5.6 (Tesseract trong container, không mạng, không ghi DB):

- Poster NV mới có nhãn (6 ảnh): chức vụ 6/6, ngày gia nhập 6/6, họ tên 3/6 (2 ảnh
  sai đúng 1 dấu thanh, 1 poster khó bị bỏ trống có chủ đích). Cả 3 đều đã bị REVIEW.
- Probe 108 biến thể/ảnh cho dòng họ tên (mask trắng/mềm/giãn nét, xám, autocontrast,
  scale 2–4, model employee/fast/general, vie/vie+eng): tốt nhất chỉ sửa 2/5 và bản
  đúng có confidence thấp hơn bản sai → không chọn tự động được; lỗi dấu ảnh 4 không
  biến thể nào sửa. **Không đưa preprocessing mới vào mặc định.**
- Bổ nhiệm: 6/6 hồ sơ live chỉ kẹt ngày ký (ngày/tháng viết tay mực xanh). Đọc lại
  riêng ô số (whitelist 0–9, 27 biến thể) trên 2 ảnh có nhãn: tháng 0/54 đúng → giữ REVIEW.
- Dữ liệu live: so `ocr_json.fields` với giá trị đã lưu, người dùng chỉ sửa 2 giá trị
  (họ tên) trên 46 hồ sơ; chức vụ/công trình chưa bị sửa lần nào → từ điển gợi ý
  không có mục tiêu đo được lúc này.
- Hướng có lợi thực tế: hỗ trợ người duyệt (hiện crop dòng ngày ký cạnh ô nhập) và
  mở rộng tập gold có nhãn (nhất là Điều chuyển) trước khi thử lại thuật toán.

## Thứ tự đề xuất

1 → 3 (mục cache/payload) → 2 → 4. Giai đoạn 1 giải quyết ngay lỗi người dùng gặp;
phần backend nhỏ có lợi tức nhanh; UI và thuật toán cần nhiều vòng nghiệm thu hơn.
Mỗi giai đoạn: chạy `scripts/verify_system.py` + `tests/frontend.test.cjs`, backup và
READY như quy trình rollout hiện có trong `docs/SESSION_HANDOFF.md`.
