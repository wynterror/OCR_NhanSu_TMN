# PowerShell5.1 CPU cao khi chẩn đoán rollback

**C?p nh?t cu?i 2026-11-18:** ?? ho?n t?t strict rollback/UID proof, backup m?i17/18/restore17 v? deployment Docker LAN SUCCESS.141 tests PASS v? nghi?m thu API/Edge th?t PASS. T?i li?u CPU b?n d??i l? l?ch s?; xem [ROLLBACK_READINESS.md](ROLLBACK_READINESS.md) v? checkpoint ??u handoff tr??c khi ch?y l?i script.


Kiểm chứng ngày 2026-11-18, Asia/Saigon. Phạm vi chỉ debug/chẩn đoán; **không deploy, commit snapshot, rebuild, migration hoặc sửa dữ liệu**.

## Nguyên nhân có bằng chứng

Lỗi ở final serialization trong `inspect_rollback.ps1`, không phải vòng đệ quy canonical trong lần chạy thật được tái hiện. Dòng đọc `original_stage_exit_codes` dùng `Get-Content`: chuỗi trả về mang ETS properties `PSPath`, `PSParentPath`, `PSChildName`, `PSDrive`, `PSProvider`, `ReadCount`. `ConvertTo-Json -Depth 20` duyệt đồ thị provider/drive đó, gây CPU cao; log nhìn thấy vẫn chỉ là vài dòng exit-code ngắn.

- Tái hiện inspector nguyên bản trên Docker thật với Job timeout15s: timeout.
- Instrumentation từng bước: canonical/so sánh hoàn tất nhanh, kẹt tại `serialize-report`; cô lập tiếp xác định `serialize-field-original_stage_exit_codes` (timeout10s).
- Kiểm tra kiểu/thuộc tính trên dòng log thật xác nhận Get-Content có các property trên, còn `[IO.File]::ReadAllLines` trả chuỗi CLR chỉ có `Length`. Không xuất giá trị ENV/Cmd.
- Sửa đọc log bằng `[IO.File]::ReadAllLines(..., UTF8)`, giữ regex lọc exit-code. Lần cuối standalone PowerShell5.1/Docker thật **PASS, 4344ms**, worker exit0; báo cáo `.cache/rollback-diagnostic-20261118T042213Z-5de8fc9c.json`.

`ConvertTo-RollbackCanonicalJson` cũng được bảo vệ: sao chép string CLR để bỏ ETS metadata trước serializer, giới hạn depth32/nodes4096/time2s, chỉ duyệt kiểu dữ liệu JSON hỗ trợ. Không biến null thành chuỗi rỗng hoặc bỏ thứ tự array. Đây là bảo vệ bổ sung; không coi canonical recursion là nguyên nhân đã tái hiện.

## Timeout và trạng thái

- Lệnh standalone inspector mặc định gọi `run_rollback_diagnostic.py`, chạy worker PowerShell5.1 riêng trong Windows Job. Tiến trình được tạo suspended, gắn Job rồi mới resume; không cho breakaway. Timeout dừng và xác minh hết **cây tiến trình được tạo cho diagnostic**, không kill theo tên/PID người dùng cung cấp và không dừng Docker daemon/container.
- Worker ghi stage, thời gian từng bước và elapsed vào `.cache/rollback-diagnostic-*.json` trước thao tác. Supervisor giữ stage cuối và ghi FAILED/ProcessTreeTimeout khi kẹt; exception bắt được ở worker ghi FAILED/error_type/error_stage. Không ghi raw ENV, Config hoặc ErrorRecord message.
- `complete_revocation.ps1` gọi supervisor thay vì chạy inspector trong cùng process, lưu stage/timings và FAILED/failed_stage trước xử lý lỗi tiếp. Engine/Compose preflight nằm trong worker có timeout. Chẩn đoán lỗi không tiến tới backup/rebuild/migration. Không chạy chuỗi deployment trong nhiệm vụ này.
- Giới hạn Job chỉ áp dụng diagnostic và CLI con của nó; không hứa timeout cho toàn bộ build, backup hoặc deployment. Process bị kill từ ngoài/máy mất điện không thể chạy catch; giữ report IN_PROGRESS cũ làm bằng chứng, không tự sửa lịch sử thành SUCCESS/FAILED.

Thiết kế process tree theo [Windows Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects). Không gọi taskkill theo tên, không tìm/kill PID33652 hoặc tiến trình khác tự động.

## Lệnh chẩn đoán riêng

Chạy khi lần chẩn đoán cũ đã kết thúc; không dùng `-Worker` trực tiếp hoặc `-CreateSnapshot` trong bước này:

```powershell
Set-Location D:\OCR_Quyet_Dinh
powershell.exe -NoProfile -NonInteractive -File .\scripts\inspect_rollback.ps1 -RolloutDirectory .cache\rollout-20261118-094132-ce4f53d2 -TimeoutSeconds 30
```

Đọc report mới nhất được lệnh in ra. **PASS chẩn đoán**: status=PASS, diagnostic_completed=true, worker_exit_code=0, stage=completed, không timed_out; timings có số đo, tag/source label/Env khớp. Nếu FAILED, đọc stage/error_type; không retry deployment để né lỗi.

**PASS chẩn đoán không phải PASS rollback/deployment.** Report hiện `rollback_verified=false`, `legacy_startup_verification_passed=false`: trường `User` của container là `""`, image là `null`. Chưa có bằng chứng commit stdout ID cũ; không tự coi hai cấu hình tương đương. Trước deploy, helper rollback vẫn phải xác minh image/tag/ID/source label và cấu hình khởi động/Env; nếu khác biểu diễn runtime phải có proof từ Docker cho effective config, không bỏ guard. Nhiệm vụ này không tạo probe/snapshot mới hoặc chạy guard có commit.

## Dữ liệu và điều kiện trước deploy

Kiểm tra chỉ đọc cuối: DB17.12, **17 bản ghi/18 file hiện tại**, backup cũ16 bản ghi/17 file. Sau khi loại đúng các record có ảnh chưa nằm trong inventory backup, fingerprint16 bản ghi cũ khớp; hash17 file cũ khớp. Thêm1 record/file đã phát sinh ngoài các thao tác diagnostic của nhiệm vụ này; không đọc/in nội dung nhân sự để báo cáo. Bằng chứng `.cache/diagnostic-data-preservation-20261118.json`.

`check_deployment.py --phase before` **FAIL an toàn** vì backup không còn đại diện đầy đủ DB hiện tại. Không xóa hoặc ghi đè backup cũ. Lần deploy tiếp theo cần backup mới, restore/migration PostgreSQL17 riêng PASS và xác minh rollback trước khi rebuild. Web vẫn image cũ, health200/OpenAPI chưa revoke/restore; không báo deployment SUCCESS.

## Regression đã chạy

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_rollback_image.py tests/test_diagnostic_runtime.py -q --tb=short -o cache_dir=.cache/pytest-stuck-cache --basetemp=.cache/pytest-stuck-final-20261118c --junitxml=.cache/powershell-stuck-final.xml
```

Kết quả cuối **29 PASS, 0 FAIL/ERROR/SKIP**:20 test PowerShell5.1 với Docker mock (gồm User null/empty phải có proof hoặc bị chặn),9 tests runtime PowerShell/Windows thật: ETS string, cycle/depth/nodes/unsupported object, JSON semantics, CPU timeout giết đúng child và giữ process ngoài Job, supervisor FAILED/stage, complete catch không rollout. Docker thật được kiểm riêng bằng lệnh read-only ở trên. Parse4 PowerShell scripts và py_compile đạt. Không chạy lại toàn bộ pytest hoặc migration trong nhiệm vụ debug; full107/PG17 baseline91 là lịch sử.

Lượt pytest đầu dùng temp mặc định bị18 setup ERROR do quyền thư mục temp; dùng basetemp mới trong workspace rồi chạy lại đạt. Không thay expected để bỏ lỗi nghiệp vụ. Khi chạy lại nên chọn tên basetemp mới; không cần xóa cache/cluster/volume cũ.
