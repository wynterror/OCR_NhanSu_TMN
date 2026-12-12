"""Record SUCCESS only from the completed operator acceptance report; no PII."""
from datetime import datetime
from pathlib import Path
import argparse
import json
import re

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--report', type=Path, required=True)
args = parser.parse_args()
path = args.report.resolve()
if not path.is_relative_to((ROOT / '.cache').resolve()):
    parser.error('Expected private workspace report')
result = json.loads(path.read_text(encoding='utf-8-sig'))
required = ('backup_verified','db_container_unchanged','postgresql_healthy',
            'api_acceptance_passed','real_lan_ui_acceptance_passed','revoked_excluded_from_excel')
if result.get('status') != 'SUCCESS' or not all(result.get(key) is True for key in required) or result.get('excel_columns') != 7 or result.get('severe_runtime_errors') != 0:
    parser.error('Refusing to document unverified deployment SUCCESS')
for key in ('new_app_container','new_app_image','rollback_image_id'):
    if not re.fullmatch(r'(?:sha256:)?[a-f0-9]{64}',result.get(key,'')):
        parser.error('Invalid runtime identity')
marker = path.name
now = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %z')
message = (
    f'### Deployment SUCCESS — {now}\n\n'
    f'- Bằng chứng operator: `.cache/{marker}`. App container `{result["new_app_container"][:12]}`, image `{result["new_app_image"]}`; PostgreSQL Healthy, container/volume DB giữ nguyên.\n'
    f'- Backup đã kiểm chứng; {result["original_documents_preserved"]} bản ghi và {result["original_files_preserved"]} file cũ được đối chiếu bảo toàn. Không sửa hồ sơ nhân sự để thử nghiệm.\n'
    '- OpenAPI revoke/restore, API thật và giao diện LAN trên browser máy chủ đã PASS; hộp thoại/lý do bắt buộc, thu hồi/khôi phục dữ liệu giả lập, Excel7 cột/loại revoked, ảnh/OCR giữ nguyên; không có runtime ERROR/CRITICAL/Traceback trong cửa sổ rollout. Chưa coi đây là kiểm thử từ máy khác/VLAN khác.\n'
    '- Giữ thêm đúng1 bản ghi/ảnh giả lập để kiểm toán, kết thúc ở trạng thái đã thu hồi. Không xóa vật lý DB/volume/ảnh; prototype chưa có auth/HTTPS, không Internet.\n'
    f'- Rollback image ID `{result["rollback_image_id"]}`. Không dùng image cũ không biết lọc revoked sau khi đã có audit thu hồi; không downgrade/xóa schema.\n'
)
handoff = ROOT/'docs/SESSION_HANDOFF.md'
text = handoff.read_text(encoding='utf-8')
if marker not in text:
    text = text.replace('## 1. Đọc nhanh khi tiếp tục', message + '\n## 1. Đọc nhanh khi tiếp tục',1)
    text = re.sub(r'Cập nhật/xác minh: \*\*.*?\*\*',f'Cập nhật/xác minh: **{now} — deployment đã nghiệm thu thật**',text,count=1)
    text = re.sub(r'- \*\*Mới nhất[^\n]+',f'- **Mới nhất:** deployment SUCCESS, bằng chứng `.cache/{marker}`; xem checkpoint nghiệm thu ngay đầu tài liệu. Các checkpoint chờ Docker bên dưới là lịch sử.',text,count=1)
    handoff.write_text(text,encoding='utf-8')
changelog=ROOT/'docs/CHANGELOG.md'
text=changelog.read_text(encoding='utf-8')
if marker not in text:
    position=text.find('\n## ')
    entry=f'\n## {now} — Deployment Thu hồi/Khôi phục đã nghiệm thu\n\n'+message.split('\n\n',1)[1]+'\n'
    text=text[:position]+entry+text[position:] if position>=0 else text+entry
    changelog.write_text(text,encoding='utf-8')
report=ROOT/'docs/DEPLOYMENT_VERIFICATION.md'
text=report.read_text(encoding='utf-8')
if marker not in text:
    title,rest=text.split('\n',1)
    report.write_text(title+'\n\n'+message+'\nCác phần bên dưới là lịch sử trước nghiệm thu.\n'+rest,encoding='utf-8')
print('Handoff/changelog/deployment report updated from verified live acceptance.')
