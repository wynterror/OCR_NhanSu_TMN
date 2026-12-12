# Candidate ranking và tính nhất quán OCR — v0.3.3

Ngày 2026-11-21. **Deployment đã nghiệm thu thật; độ chính xác tên còn PARTIAL/REVIEW.** Tiếp tục source v0.3.2, không reset các thay đổi trước. Từ yêu cầu CONTINUE, toàn bộ kiểm thử ghi dữ liệu dùng PostgreSQL/storage riêng; production chỉ GET/SELECT và cập nhật container app. Không thêm hồ sơ/audit test production.

## Root cause và bản sửa

1. Ranking cũ xét ưu tiên `:vie` trước chất lượng field/dòng. Metadata thật ở fixture02: candidate mean79,2/min0 được chọn trước dòng retry mean94,7/min92. Bản vá0 ban đầu đã chặn trường hợp đó nhưng vẫn còn ưu tiên theo source và chưa xử lý đầy đủ null/-1/NaN/string không hợp lệ.
2. `vie.traineddata` khác hẳn giữa host và image Debian; cùng nhãn `vie+eng` không có nghĩa cùng model. A/B giữ nguyên image, input pixels, OEM/PSM/preprocessing, chỉ đổi model ROI đã phục hồi mức khớp của Windows. Không quy mọi sai khác cho hệ điều hành.
3. Nhánh config model mới từng truyền dấu ngoặc kép thành một phần đường dẫn trên Windows (`pytesseract` dùng `shlex(posix=False)`). Test thật phát hiện lỗi tải traineddata; đã sửa cấu hình đường dẫn và chạy lại bốn poster. Không chỉnh TESSDATA_PREFIX toàn process vì OCR chạy đồng thời.
4. Guard package ban đầu dừng vì `Path` trên Windows sắp xếp không phân biệt hoa thường, Linux phân biệt hoa thường. Chuẩn hóa thứ tự bằng relative POSIX string; guard vẫn so sánh toàn bộ byte/hash image và source. Lần thất bại chỉ ở container riêng, không triển khai khi guard chưa đạt.

`app/employee_candidates.py` chuẩn hóa confidence:0 vẫn là0; -1, null, bool, NaN/Infinity, ngoài0–100 và chuỗi không phải số → unknown. Không có phép so sánh string với số hoặc truthiness làm mất0. Confidence từ từng token được tổng hợp cho toàn field; có minimum và cờ thiếu confidence, không che token lỗi bằng average cao.

Thứ tự chọn:

1. Có field/value/anchor và bbox hữu hạn, hợp lệ, nằm trong vùng đã được extractor xác nhận; token giao cạnh bị loại trước khi tạo candidate. Vùng đề xuất từ anchors không có biên chắc chắn vẫn REVIEW.
2. Ưu tiên provenance của vùng đã xác minh, rồi mức bằng chứng confidence. Zero/unknown/thiếu token confidence không được ưu tiên nhờ language/source.
3. So sánh **nguyên field**, nhóm các candidate có cùng base phrase, xem hỗ trợ từ các lượt OCR và sự đa dạng cấu hình ngôn ngữ. Không dành ưu tiên cho một tên language/source cụ thể; không chọn vì chuỗi dài hơn.
4. Trong cùng base phrase được nhiều lượt hỗ trợ, có thể giữ spelling nguyên field đã được OCR quan sát có dấu đầy đủ hơn để người dùng đối chiếu. Đây là lựa chọn preview, **không chứng minh dấu đúng**. Không trộn từ/ký tự của nhiều candidate, không khôi phục dấu bằng từ điển.
5. Spelling/phrase mâu thuẫn, token yếu, candidate bị loại hoặc vùng chưa tin cậy → REVIEW. Không hạ ngưỡng để biến trường chưa rõ thành SUCCESS. Zero chỉ có một candidate vẫn là REVIEW.

Các field giữ ranh giới Họ tên/Chức vụ, dừng tại anchor kế tiếp, giữ chức vụ nhiều dòng và QS/QA/QC/dấu gạch ngang. Lời chào ngoài khung bị loại bằng hình học, không blacklist từ ngữ. Parser và OCR Điều1 không sửa.

## Môi trường thực tế

| Thành phần | Windows | Docker Linux |
|---|---|---|
| Python | 3.12.14 | 3.11.18 |
| Tesseract | 5.4.0.20240606 | 5.3.0 |
| Leptonica | 1.84.1 | 1.82.0 |
| Pillow | 12.3.0 | 12.3.0 |
| pytesseract | 0.3.13 | 0.3.13 |
| OpenCV | Không cài | Không cài |
| TESSDATA_PREFIX trước thử nghiệm | Không đặt | Không đặt |
| vie mặc định | 7.763.728 byte | 531.275 byte |
| eng mặc định | 4.113.088 byte, cùng SHA-256 | Cùng Windows |

SHA-256:

- vie Windows/ROI primary: `164d9bed7e5a6444586d39434cc1adf4df976cfe23cffd6468e444c94703640a`.
- vie Debian/general/cross-check: `79df64caf7bcfb2a27df5042ecb6121e196eada34da774956995747636d5bfa1`.
- eng: `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`.

Model được sao chép từ hai installation đang có, khoảng12,4MB tổng; không tải engine/mô hình AI mới, không GPU. vie primary đối chiếu Git blob của repository Tesseract chính thức khớp; LICENSE Apache-2.0 đi kèm. Xem [ocr_models/README.md](../ocr_models/README.md).

General OCR giữ `vie+eng`, OEM1/PSM3 và model Debian trong production. **Không thay model toàn ảnh/Điều chuyển.** NEW_EMPLOYEE dùng thư mục model ROI rõ ràng: primary `vie+eng`, kiểm chứng `vie`, rồi profile nhỏ `vie` khi các field còn mâu thuẫn; retry field dùng PSM7 hoặc PSM6 nếu nhiều dòng. Các model ROI giống nhau trên hai OS. Upscale3x/kéo ngang1,5x/white segmentation và gray retry giữ thiết lập đã benchmark. Giới hạn6 ROI calls/20s, mỗi call tối đa5s, khoảng6M pixel cộng padding; general OCR một lần, semaphore vẫn2.

`app/ocr_runtime_manifest.json` khóa version/hash OCR đã thử. Docker build và startup từ chối drift; health trả fingerprint. Pillow/pytesseract pin đúng version hiện có. Đây là runtime OCR được kiểm chứng, không phải cam kết mọi dependency/base image tái tạo byte-for-byte: thay đổi engine/library/model phải benchmark và duyệt manifest lại. Windows engine khác nên không được chứng nhận là Docker, dù ROI fields của bốn ảnh sau sửa đã khớp nhau.

Input SHA, prepared-pixel SHA, language/order, OEM/PSM/size/mode được ghi trong report riêng. Các ROI đầu vào so sánh trên hai OS có cùng pixel SHA; kết quả ba field của cả4 poster khớp nhau. General OCR/raw text/số lượt retry có thể khác; không tuyên bố mọi ảnh tương lai sẽ bit-identical.

## Bốn ảnh thật và benchmark

Đều dùng **poster đầy đủ**, không chỉ crop. Fixture01–04 tương ứng bốn ảnh `Data/chao_mung*.png`; không thiếu fixture02. Ground truth và giá trị field/candidate giữ riêng trong.cache. Ca01 từ giữa tên trên ảnh là “Thành”, khác prompt “Thanh”; ca04 cách viết dấu trong tên theo yêu cầu cần chủ dữ liệu đối chiếu. Không sửa nhãn theo output để báo đúng.

| Ca | Tên sau sửa | Chức vụ sau sửa | Ngày | Trạng thái |
|---|---|---|---|---|
| 01 | Chưa exact; dấu tên còn khác nhãn | Exact; QA - QC giữ nguyên | Exact | REVIEW |
| 02 | Exact theo ảnh gốc | Exact | Exact17/11/2026 | REVIEW vì candidate khác nhau |
| 03 | Exact | Exact cả chức vụ dài/QS/gạch ngang/phần sát mép | Exact | REVIEW vì candidate khác nhau |
| 04 | Chưa exact theo nhãn yêu cầu; không tự đổi dấu | Exact, không có lời chào ngoài khung | Exact | REVIEW |

So sánh trước là **v0.3.2 hiện có**, không dùng lại baseline v0.3.1 để phóng đại mức cải thiện. Bốn ảnh hiệu chỉnh, chưa có holdout/negative corpus; không phải độ chính xác toàn hệ thống.

| Metric | Linux trước | Linux sau | Windows trước | Windows sau |
|---|---:|---:|---:|---:|
| Tên exact | 1/4 | 2/4 | 2/4 | 2/4 |
| Chức vụ exact | 3/4 | 4/4 | 3/4 | 4/4 |
| Ngày exact | 4/4 | 4/4 | 4/4 | 4/4 |
| Trường thiếu | 0/12 | 0/12 | 0/12 | 0/12 |
| Outside-box leakage | 0/4 | 0/4 | 0/4 | 0/4 |
| REVIEW | 4/4 | 4/4 | 4/4 | 4/4 |
| Substitution chỉ khác dấu | 8 | 2 | 3 | 2 |
| CER tên+chức vụ | 5,23% | 1,31% | 2,61% | 1,31% |
| WER tên+chức vụ | 20,59% | 5,88% | 11,76% | 5,88% |
| Mean OCR+classification+extraction | 1,527s | 1,958s | 2,786s | 3,113s |
| Memory theo phương pháp từng OS | 125,30MiB | 137,10MiB | 209,89MiB | 209,93MiB |

Linux memory là cgroup memory.peak của container probe, gồm native/file cache; Windows là RSS controller Python+child Python+Tesseract lấy mẫu50ms. **Không so trực tiếp hai phương pháp**, không phải peak tuyệt đối/latency SLA; thời gian không gồm HTTP/storage/DB. Warmup0, concurrency1, máy không được cô lập tải hệ thống. N=4 không đủ p95 ổn định; false positive rate N/A vì không có negative corpus gán nhãn. CER/WER dùng NFC casefold, Levenshtein code points/whitespace syllables; lỗi dấu đếm substitution có cùng base, không bao gồm missing/deletion. Summary `.cache/ranking-benchmark-summary.json` chứa các report nguồn.

## Kiểm chứng và triển khai

- Full suite253 PASS/0 FAIL/ERROR/SKIP trên PostgreSQL17.12 riêng:212 unit/regression,41 integration PostgreSQL; report cuối `.cache/system-verification-d42a3cd8970a4ab79bfc93a349bcce27`. Một số integration dùng OCR stub để kiểm tra API, không gọi đó là accuracy engine. Bốn poster thật và ảnh Điều chuyển được OCR thực riêng. Guard unit6 PASS sau sửa portable checksum; không cộng số test lặp vào tổng.
- Edge45/Chrome45 PASS: upload/drop/Ctrl+V/typed forms/REVIEW/date/TSV/native modal/lifecycle/workflow01–04. Browser regression API mock; live LAN audit riêng chỉ GET, không ghi production. PS5.1 parse và runtime guard tests trong suite PASS; pip check/compileall PASS. Còn Starlette TestClient deprecation warning.
- Candidate image `sha256:8e771b7e5fdcf2fe08757be8ea7b5ae9ec52d9a9f09971ec2baefa55cfff3808` đã boot API thật với PostgreSQL17/storage hoàn toàn mới, network namespace loopback riêng/no published port. Kiểm thử OCR/lưu/PATCH/Thu hồi/Khôi phục/duplicate sau thu hồi/khóa sửa/ảnh nguyên byte/XLSX3; openpyxl đọc lại phone text và native date. Proof `.cache/ranking-candidate-proof-final.json` xác minh image, package bytes và source hash.
- Backup `.cache/deployment-backup-20261121T070843Z-8815af77`:38 hồ sơ/35 audit/39 file storage;38 ảnh tham chiếu được đối chiếu. Dump SHA `799fe1e56fc0d89bdb56ad02fdde595732638dbd5b6a32e2a50bde07653dd229`. Restore/idempotent migration/rollback boot riêng PASS, không có migration schema mới.
- **SUCCESS** `.cache/ranking-deployment-result.json`: live v0.3.3/image đúng candidate, health runtime certified; DB2ebebb0be61b Healthy/volume giữ nguyên. Readonly data check `.cache/deployment-check-after-972a0b9485a3426daeca470aff5384f4.json` bảo toàn38 hồ sơ/35 audit/39 file, không thêm test record/audit. Excel3 sheet đúng7/4 cột, loại revoked. OpenAPI/crop viewer/live workflow/focus/assets/console PASS; zero severe runtime errors. Browser LAN chạy trên máy chủ, không claim máy khác/VLAN.

Rollback metadata ở `.cache/rollout-20261121-142402-3cf925b7`, tag `ocr-quyet-dinh:before-revocation-20261121-142402-3cf925b7`, imagea211e1b01d2c. Giữ image rollback local vì có thể chứa ENV; không push/share. Data guard không bị bỏ: khi cần recovery phải xác minh compatibility trên bản sao hiện tại, ưu tiên fix forward, không downgrade schema/restore đè production hoặc xóa volume. [ROLLBACK_READINESS.md](ROLLBACK_READINESS.md) là quy trình nền. READY đã stale sau rollout; không chạy lại lệnh với report cũ.

## File và phân tách package

Workspace không phải Git repository; `git status`/`git diff` không dùng được. Đối chiếu snapshot `.cache/employee-roi-source-before` và `.cache/candidate-ranking-before-continue`; không discard/reset. Số “25 file” trong context không được coi là Git diff đã xác minh. Kiểm kê41 file gồm cả ROI/frontend/tests từ trước và phần CONTINUE, tại `.cache/ranking-file-audit.json`; danh sách theo nhóm bên dưới.

| Nhóm | File |
|---|---|
| Production OCR/backend | `app/employee_candidates.py`, `employee_roi_ocr.py`, `employee_region.py`, `ocr_runtime.py`, `ocr_runtime_manifest.json`, `document_processing.py`, `new_employee_extractor.py`, `main.py` |
| Frontend từ giai đoạn trước | `static/index.html`, `static/app.js` |
| Packaging/model | `Dockerfile`, `requirements.txt`, `ocr_models/README.md`, `LICENSE`, `employee/vie.traineddata`, `employee/eng.traineddata`, `fast/vie.traineddata` |
| Tests | `tests/test_employee_candidates.py`, `test_employee_spatial.py`, `test_ocr_runtime.py`, `test_candidate_proof.py`, `test_system_integration.py`, `frontend.test.cjs` |
| Tools hiện hành | `scripts/compare_ocr_environments.py`, `verify_candidate_runtime.py`, `check_candidate_proof.py`, `check_readiness.py`, `check_deployment.py`, `deploy_revocation.ps1`, `verify_workflow_samples.py`, `accept_workspace_employee.py`, `audit_workflow_ui.cjs`, `benchmark_employee_roi.py`, `benchmark_workspace.py`, `deploy_workspace.ps1` |
| Docs | `README.md`, `docs/CANDIDATE_RANKING.md`, `EMPLOYEE_ROI_OCR.md`, `SESSION_HANDOFF.md`, `CHANGELOG.md`, `SYSTEM_VERIFICATION.md` |

Dockerfile chỉ COPY app/static/models/requirements; .dockerignore loại.cache/Data/storage khỏi build context. Thư mục scripts không được COPY vào image; đã kiểm tra image thật không có.cache/scripts/Data/.env. Không sửa skills, Compose, parser.py, ocr.py Điều1, schema migrations hay dữ liệu đã lưu. Không log raw OCR/ENV/secrets; crop thật chỉ tạo trong RAM, screenshot chỉ fixture giả lập.

Đã siết NTFS ACL cho31 artifact ground truth/benchmark theo tài khoản sở hữu, giữ quyền operator/SYSTEM/Administrators. Lệnh Set-Acl với backup báo lỗi; kiểm tra chỉ đọc sau đó xác nhận cả50 node của backup không có Allow rule ngoài các principal tin cậy,0 node không kiểm tra được. Backup ACL đã được xác minh tại.cache/ranking-backup-acl-verification.json; không take ownership hoặc ép vượt quyền. Các report áp ACL trước đó được giữ nguyên lịch sử. Tất cả vẫn tách khỏi Git/image/application logs; không coi Git ignore là thay thế kiểm soát truy cập.

## Vận hành và phần chưa xong

Hồ sơ cũ **không tự OCR lại**; duplicate SHA vẫn trả dữ liệu cũ. Không dùng upload lại để mong tự khôi phục hoặc sửa OCR của hồ sơ đã thu hồi. Đối chiếu crop/ảnh gốc và sửa/xác nhận thủ công theo quy trình được phép.

Hai tên ca01/04 vẫn cần người có dữ liệu gốc xác minh; không thay dấu bằng từ điển/LLM. Cần holdout và ảnh nguồn tốt hơn trước khi tuyên bố accuracy rộng hơn hoặc thay engine. Windows path model có khoảng trắng cần alias8.3; nếu hệ thống không hỗ trợ, dùng thư mục không khoảng trắng thay vì tải nhầm model. Prototype chưa auth/HTTPS, chỉ nội bộ được phép.

```powershell
Set-Location D:\OCR_Quyet_Dinh
.\.venv\Scripts\python.exe scripts/verify_system.py
docker compose exec -T app python -m app.ocr_runtime --verify
.\.venv\Scripts\python.exe scripts/compare_ocr_environments.py --docker --ground-truth .cache/employee-groundtruth.json --label recheck
# Rollout lần sau: backup/rollback/PG17/candidate proof/READY MỚI, rồi:
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/deploy_revocation.ps1 -Backup <backup-moi> -Readiness <ready-moi> -CandidateProof <proof-moi>
```

Tài liệu chính thức: [các bộ traineddata](https://tesseract-ocr.github.io/tessdoc/Data-Files.html), [OEM/PSM và thứ tự language](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html). Không đồng nhất confidence với xác suất đúng hoặc suy mọi khác biệt Windows/Linux chỉ từ version.
