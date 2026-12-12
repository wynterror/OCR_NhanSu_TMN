# Nhận diện khung nhân viên mới — v0.3.2

**Cập nhật tiếp nối v0.3.3:** xem [CANDIDATE_RANKING.md](CANDIDATE_RANKING.md). Ranking đã bỏ ưu tiên tuyệt đối language/source, chuẩn hóa confidence, cố định model ROI giữa Windows/Linux và dùng tối đa6 ROI calls. Benchmark/triển khai hiện hành nằm ở tài liệu mới; các số v0.3.2 bên dưới giữ làm lịch sử.

Phạm vi ngày 2026-11-21: sửa OCR ảnh chào mừng nhân viên mới. Không sửa `app/parser.py`, `app/ocr.py`, schema, dependency hoặc dữ liệu đã lưu. Không có danh sách tên người, chức vụ mẫu hay tọa độ poster cố định trong production code.

## Lỗi, nguyên nhân và bằng chứng

| Ca | Nguyên nhân đã tái hiện | Bằng chứng trước sửa | Sửa và regression |
|---|---|---|---|
| 01 | Font trắng, hẹp làm mất dấu và nhầm chữ viết tắt; confidence trung bình cao không chứng minh đúng | Baseline đọc đủ trường nhưng tên/chức vụ không exact match nhãn đối chiếu | OCR khung, kiểm tra token yếu, lưu candidate mâu thuẫn và REVIEW; dấu/chữ viết tắt vẫn chưa hoàn toàn đúng |
| 02 | General OCR PSM3 bỏ qua hai dòng trong khung | Tên/chức vụ null, ngày có giá trị; ảnh gốc thực sự tồn tại | Tìm khung từ hình học và OCR riêng; cả ba trường khớp nhãn trong lần benchmark Windows |
| 03 | Chữ dài, sát mép khung và font hẹp; general OCR bỏ dòng, đọc tháng không hợp lệ | Ba trường thiếu ở baseline | Giữ toàn bộ phần trong khung, decondense có giới hạn, OCR dòng riêng; tên/chức vụ dài/ngày khớp trong benchmark Windows |
| 04 | Extractor cũ nối hai dòng tiếp theo của raw OCR mà không kiểm tra vị trí | Chức vụ chứa lời chào nằm ngoài khung | Chỉ token nằm hoàn toàn trong ROI; không blacklist lời chào. Chức vụ khớp, cách viết tên theo yêu cầu vẫn cần đối chiếu |

Nhãn đối chiếu dùng mã fixture01–04, giữ riêng trong `.cache`. Với ca01, từ giữa tên trên ảnh là “Thành”, khác “Thanh” trong prompt. Với ca04, dấu trong tên theo yêu cầu cần được chủ dữ liệu xác minh với ảnh; không đổi tên theo suy đoán. Các số dưới đây là mức khớp bộ nhãn hiệu chỉnh này, không phải độ chính xác chung của OCR nhân sự.

## Pipeline trước và sau

```mermaid
flowchart LR
  A[Ảnh gốc] --> B[General OCR và classifier]
  B --> C{Loại tài liệu}
  C -->|Điều chuyển| D[Parser Điều 1 giữ nguyên]
  C -->|Nhân viên mới| E[Đề xuất khung từ màu và hình học]
  E --> F[OCR khung và xác minh anchors]
  F --> G[Token trong ROI và ghép dòng theo vị trí]
  G --> H[Candidate và OCR lại dòng khi cần]
  B --> I[Ngày từ anchor Ngày gia nhập]
  H --> J[3 trường và REVIEW theo từng trường]
  I --> J
  C -->|Chưa rõ| K[Xác nhận loại trước extraction]
```

Trước sửa: general OCR → classifier → regex trên raw text; chức vụ có thể nuốt dòng ngoài khung. Sau sửa: general OCR chỉ cung cấp classification/ngày/anchors sơ bộ; tên/chức vụ dùng bằng chứng hình học. Ngày đúng được giữ nguyên, chỉ retry vùng dòng có anchor gia nhập khi ngày thiếu/không hợp lệ; không dùng ngày sinh thay thế.

## Vùng ảnh và candidate

- `app/employee_region.py`: HSV mask vàng, closing nhỏ, connected components, kích thước/aspect ratio/fill và độ phủ đủ bốn cạnh; score là độ phủ cạnh nhỏ nhất, **không phải xác suất**. Crop vào trong nét viền, tọa độ quy về ảnh gốc. Khung chỉ được xác minh sau khi OCR tìm được cả anchor tên và chức vụ. Nhiều khung không phân biệt được → REVIEW, không chọn tùy ý.
- Không có viền: ghép cặp anchors gần nhau từ OCR boxes, tách cột xa nhau. Vùng chỉ là đề xuất, diện tích dưới30% ảnh và luôn REVIEW. Không mặc định toàn poster là information box; fallback có thể thiếu phần chức vụ xuống dòng khi không có ranh giới chắc chắn.
- `app/employee_roi_ocr.py`: tâm token và toàn bộ diện tích bbox phải nằm trong ROI (chỉ epsilon số học). Token cắt qua cạnh bị bỏ. Ghép dòng theo khoảng cách và dừng tại field anchor kế tiếp; giữ dấu gạch ngang, QS/QA/QC; không chọn chuỗi dài hơn vì độ dài.
- Hai lượt kiểm chứng khung: white-text segmentation `vie+eng`, rồi `vie` đối chiếu. Candidate `vie` đủ confidence được ưu tiên theo benchmark hiệu chỉnh; OCR dòng PSM7/PSM6 cho trường còn mâu thuẫn, không chạy lặp toàn ảnh. Chữ số trong acronym bất thường được giữ trong evidence như ambiguous, không đổi0 thànhO/Q.
- Mỗi candidate lưu field/value/source/bbox/confidence trung bình và nhỏ nhất/anchor/region/validation. Vùng xác minh ưu tiên hơn fallback general; các candidate mạnh khác nhau hoặc token yếu vẫn REVIEW. Confidence không được dùng như xác suất đúng. Không hợp nhất từng ký tự từ tên khác nhau và không dùng từ điển tên.
- Probe Docker thật bổ sung phát hiện một candidate tiếng Việt có từ cuối confidence0 nhưng vẫn thắng dòng retry rõ. Ranking đã chặn ưu tiên ngôn ngữ trong trường hợp đó; giữ giá trị OCR trong evidence và REVIEW, chọn candidate có hỗ trợ tốt hơn, không sửa ký tự bằng heuristic. Có regression riêng theo metadata đã đo.
- Nguồn nghiệp vụ nhân viên mới chỉ ba trường; full OCR, ngày sinh, liên hệ và ảnh chân dung không được sao chép thêm vào OCR JSON/text. Evidence cần thiết ở JSONB; API chỉ trả region/field_review/version, không trả toàn candidate.

Giới hạn: tối đa5 ROI OCR, deadline20s, mỗi subprocess tối đa5s; general OCR giữ timeout50s hiện có. Detector tối đa1,5 triệu pixel/cạnh1200; ảnh OCR resize khoảng6 triệu pixel cộng padding16px, xử lý tuần tự; semaphore toàn ứng dụng vẫn2. Không thêm OpenCV, PaddleOCR, GPU hoặc mô hình mới. Phóng3x, kéo ngang1,5x và các biến thể white/gray được so sánh trực tiếp với các biến thể2x, PSM6/7/13; không áp dụng CLAHE/adaptive threshold chưa chứng minh.

## Kết quả benchmark Windows

Tesseract5.4.0.20240606; bốn ảnh thật, concurrency1, không warmup, baseline module chụp trước sửa. Cả hai pipeline dùng cùng general OCR cho mỗi ảnh; pipeline mới cộng thời gian ROI. Bộ ảnh này được dùng hiệu chỉnh, chưa có tập holdout.

| Metric | Baseline | ROI mới |
|---|---:|---:|
| Tên exact match | 0/4 | 2/4 |
| Chức vụ exact match | 0/4 | 3/4 |
| Ngày gia nhập exact match | 3/4 | 4/4 |
| Trường thiếu | 5/12 | 0/12 |
| Chức vụ nhiễm lời chào ngoài khung | 1/4 | 0/4 |
| REVIEW | 3/4 | 4/4 |
| CER tên + chức vụ | 83,01% | 2,61% |
| WER tên + chức vụ | 97,06% | 11,76% |
| Substitution chỉ khác dấu, trên các ký tự được căn chỉnh | 6 | 3 |

CER tính Levenshtein trên Unicode NFC casefold; WER tách theo whitespace, tức âm tiết Việt. Trường thiếu được tính deletion, vì thế baseline CER cao; số lỗi dấu không bao gồm deletion và phải đọc cùng tỷ lệ thiếu/CER. Leakage đối chiếu phần chức vụ và phần dư với nhãn từng ảnh; synthetic boundary tests bổ sung các vị trí ngoài khung. Không có negative corpus gán nhãn nên **false positive rate N/A**. Bốn ảnh không đủ p95 ổn định. RAM là sampled working set Python + Tesseract con mỗi50ms, không phải peak tuyệt đối; chưa tách peak baseline/new, không tuyên bố RAM giảm.

Thời gian/RAM, artifact cuối cùng và kết quả Docker được ghi ở checkpoint nghiệm thu bên dưới và SESSION_HANDOFF; không dùng kết quả Windows để suy ra engine Linux cho mọi trường.

Lần Windows cuối `.cache/employee-roi-benchmark-f7e9d178d1404711b72bb5b5b74ec428`: trung bình0,840s →1,957s; sampled peak chung111,95MiB. Full regression cuối209 PASS/0 FAIL/ERROR/SKIP trên PostgreSQL17.12 riêng; Edge45 và Chrome45 PASS, không chạy hai browser clipboard song song. Baseline trước sửa186 PASS đã được chạy lại. Lượt phát triển từng có assertion glyph exact không đạt và lỗi focus khi nút bị disable lúc mở modal: giữ số liệu benchmark glyph chưa đúng, bắt buộc REVIEW thay vì báo OCR đúng; sửa focus thực tế, test modal cuối đã PASS. Còn Starlette TestClient deprecation warning.

## File thay đổi

| Nhóm | File |
|---|---|
| Backend/OCR | `app/employee_region.py` (mới), `app/employee_roi_ocr.py` (mới), `app/document_processing.py`, `app/new_employee_extractor.py`, `app/main.py` |
| Frontend | `static/index.html`, `static/app.js` |
| Kiểm thử | `tests/test_employee_spatial.py` (mới), `tests/test_system_integration.py`, `tests/frontend.test.cjs` |
| Kiểm chứng/triển khai | `scripts/benchmark_employee_roi.py` (mới), `scripts/benchmark_workspace.py`, `scripts/verify_workflow_samples.py`, `scripts/accept_workspace_employee.py`, `scripts/audit_workflow_ui.cjs`, `scripts/deploy_workspace.ps1` |
| Tài liệu | `README.md`, `docs/EMPLOYEE_ROI_OCR.md` (mới), `docs/SESSION_HANDOFF.md`, `docs/CHANGELOG.md`, `docs/SYSTEM_VERIFICATION.md` |

Không có Git repository ở workspace: đã kiểm `git status`/`git diff`, không có diff Git để báo. Danh sách source được đối chiếu với snapshot `.cache/employee-roi-source-before`; parser/OCR Điều1 byte-for-byte không thay đổi. Không sửa Dockerfile/Compose/requirements/skills hoặc chạy migration schema mới.

## Kiểm thử và cách đối chiếu

```powershell
.\.venv\Scripts\python.exe scripts/verify_system.py
$env:BROWSER_CHANNEL='msedge'
npm.cmd run test:frontend
$env:BROWSER_CHANNEL='chrome'
npm.cmd run test:frontend
.\.venv\Scripts\python.exe scripts/benchmark_employee_roi.py --ground-truth .cache/employee-groundtruth.json --baseline-module .cache/employee-roi-source-before/app/new_employee_extractor.py
# Chỉ đọc Data; container riêng không network/DB, không upload hồ sơ thật:
.\.venv\Scripts\python.exe scripts/verify_workflow_samples.py --docker --label employee-check --require-employee-roi
```

Unit tests: khung bo góc/đổi vị trí/độ phân giải/đường trang trí/đứt nhỏ/gần mép, không viền, fallback và cột xa nhau, token cắt cạnh, chức vụ nhiều dòng/anchor tiếp theo, candidate conflict/weak token, timeout và giữ ngày đúng. Integration dùng PostgreSQL riêng và Tesseract thật, kiểm tra lưu/ảnh nguyên byte/crop không tạo file hoặc đổi DB. Không coi mock OCR là độ chính xác engine. Test synthetic có glyph khác nhãn phải REVIEW; test boundary không được báo thành exact-match recognition.

UI có “Xem khung thông tin”, native dialog/zoom/fit, thông báo trường cần đối chiếu, original link và sửa/xác nhận. Crop được tạo trong RAM, private/no-store, không lưu debug crop thật. Chỉ screenshot fixture giả lập; không gửi ảnh ra dịch vụ ngoài. Hồ sơ cũ, kể cả VERIFIED/đã thu hồi, không tự OCR lại. Upload trùng SHA vẫn trả hồ sơ cũ; muốn cải thiện hồ sơ thật phải có quy trình đối chiếu được giao riêng.

## Triển khai và giới hạn còn lại

Chỉ rollout riêng app sau backup mới/rollback image và runtime proof/restore+migration PG17 riêng/full tests/READY còn khớp. Giữ DB container, volume và storage. Không có migration schema mới. Nghiệm thu fake API/lifecycle/Excel3, browser LAN trên máy chủ, crop viewer và readonly OCR bốn poster/ảnh Điều chuyển. Không thao tác thử trên hồ sơ thật.

**Chất lượng chưa hoàn tất:** hai tên và chức vụ ca01 chưa exact match theo nhãn hiện tại; giữ REVIEW để người dùng đối chiếu. Cần ảnh nguồn rõ hơn/nhãn được chủ dữ liệu xác nhận và tập holdout, rồi benchmark traineddata hoặc engine khác riêng nếu được yêu cầu. Không hạ ngưỡng hoặc sửa expected theo output để báo tất cả đúng. Prototype LAN vẫn chưa auth/HTTPS; kết quả browser máy chủ không chứng minh các VLAN/máy khác.

Tài liệu nền đã đối chiếu: [Tesseract ImproveQuality](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html), [Pillow ImageFilter](https://pillow.readthedocs.io/en/stable/reference/ImageFilter.html), [MDN dialog](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog), [MDN status role](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role). Đã đọc modern-web-guidance; lần truy xuất npm bị automatic approval review từ chối vì thực thi package chưa được xác minh, nên dùng tài liệu chính thức làm fallback, không giả guide ID/quote.
