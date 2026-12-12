"""Live API acceptance with ONE explicitly authorized synthetic decision.

Existing personnel records are read only. The synthetic row/image remain stored
and the row ends revoked. No physical deletion, database restore, or volume reset.
"""
from datetime import date, datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import uuid4
import argparse
import json
import urllib.error
import urllib.request

import openpyxl
import psycopg
from PIL import Image, ImageDraw, ImageFont

from backup_deployment import ROOT, source_settings, fingerprint, file_hash, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup', type=Path, required=True)
    parser.add_argument('--allow-synthetic-record', action='store_true', required=True)
    parser.add_argument('--base-url', default='http://127.0.0.1:8001')
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if urllib.parse.urlparse(args.base_url).hostname not in ('127.0.0.1', 'localhost', '192.168.2.188'):
        parser.error('Unapproved API target')
    report_path = args.report.resolve()
    if not report_path.is_relative_to((ROOT / '.cache').resolve()):
        parser.error('Report must remain private under .cache')
    backup = args.backup.resolve()
    manifest = json.loads((backup / 'manifest.json').read_text(encoding='utf-8'))
    report = {'passed': False, 'existing_personnel_records_modified': False,
              'synthetic_record_created': False, 'synthetic_record_retained': True}
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def request(path, method='GET', body=None, headers=None):
        payload = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(args.base_url.rstrip('/') + path, data=payload,
                                     method=method, headers=headers or {})
        with opener.open(req, timeout=100) as response:
            return response.read()
    def read_json(path, method='GET', body=None):
        return json.loads(request(path, method, body, {'Content-Type': 'application/json', 'X-OCR-Action': 'confirm'}))
    doc_id = None
    try:
        with psycopg.connect(**source_settings(), options='-c default_transaction_read_only=on') as conn:
            conn.execute("SET TIME ZONE 'UTC'")
            if fingerprint(conn, manifest['columns']) != (manifest['document_count'], manifest['documents_sha256']):
                raise RuntimeError('Source changed before synthetic acceptance; stop and reconcile')
        font = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 34)
        image = Image.new('RGB', (1900, 950), 'white')
        draw = ImageDraw.Draw(image)
        token = '__DEPLOYMENT_TEST__' + uuid4().hex
        lines = ['QUYẾT ĐỊNH KIỂM THỬ - DỮ LIỆU GIẢ LẬP',
                 'Điều 1. Điều chuyển công tác đối với ông Nhân Sự Kiểm Thử,',
                 'là Kỹ sư tại công trình Dự Án Giả Lập A,',
                 'nay đến làm Kỹ sư tại công trình Dự Án Giả Lập B',
                 'kể từ ngày 18/11/2026.', 'Điều 2. Tổ chức thực hiện.', token]
        for index, line in enumerate(lines):
            draw.text((50, 50 + index * 100), line, font=font, fill='black')
        stream = BytesIO()
        image.save(stream, format='PNG')
        original = stream.getvalue()
        boundary = 'OCRTest' + uuid4().hex
        multipart = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="synthetic-deployment.png"\r\nContent-Type: image/png\r\n\r\n'.encode() + original + f'\r\n--{boundary}--\r\n'.encode())
        upload = urllib.request.Request(args.base_url + '/api/documents', data=multipart,
            headers={'Content-Type': 'multipart/form-data; boundary=' + boundary}, method='POST')
        with opener.open(upload, timeout=100) as response:
            uploaded = json.load(response)
        if uploaded['duplicate']:
            raise RuntimeError('Synthetic fixture unexpectedly duplicates an existing row')
        doc_id = uploaded['document']['id']
        report.update(synthetic_record_created=True, synthetic_document_id=doc_id, synthetic_token=token)
        if not uploaded['document']['raw_text'] or uploaded['document']['confidence'] is None:
            raise RuntimeError('Real container OCR failed on the synthetic image')
        fields = dict(ho_ten=token, chuc_vu='KIEM THU GIA LAP', so_dien_thoai='0000000000',
            cong_trinh_hien_tai='DU AN GIA LAP A', cong_trinh_dieu_chuyen='DU AN GIA LAP B', ngay_dieu_chuyen='2026-11-18')
        endpoint = '/api/documents/' + doc_id
        edited = read_json(endpoint, 'PATCH', fields)['document']
        before_text = (edited['raw_text'], edited['article1_text'], edited['status'])
        revoked = read_json(endpoint + '/revoke', 'POST', {'reason': 'Kiểm thử triển khai dữ liệu giả lập'})['document']
        if not revoked['revoked_at'] or revoked['revoked_by'] is not None:
            raise RuntimeError('Revoke metadata incorrect')
        found = read_json('/api/documents?q=' + token)
        if found['documents'] or found['active_count'] != 0:
            raise RuntimeError('Revoked synthetic record remains active')
        archive = request('/api/export.xlsx?q=' + token)
        workbook = openpyxl.load_workbook(BytesIO(archive))
        if workbook.sheetnames != ['Bổ nhiệm','Điều chuyển','Nhân viên mới'] or workbook['Điều chuyển'].max_column != 7 or workbook['Điều chuyển'].max_row != 1:
            raise RuntimeError('Revoked synthetic record exported or column count incorrect')
        workbook.close()
        restored = read_json(endpoint + '/restore', 'POST', {})['document']
        if restored['revoked_at'] is not None:
            raise RuntimeError('Restore failed')
        workbook = openpyxl.load_workbook(BytesIO(request('/api/export.xlsx?q=' + token)))
        sheet = workbook['Điều chuyển']
        if sheet.max_column != 7 or sheet.max_row != 2 or sheet['D2'].value != '0000000000' or sheet['D2'].data_type != 's' or sheet['G2'].value != datetime(2026,11,18):
            raise RuntimeError('Restored synthetic Excel data mismatch')
        workbook.close()
        if request(endpoint + '/image') != original:
            raise RuntimeError('Synthetic original changed after lifecycle operations')
        if (restored['raw_text'], restored['article1_text'], restored['status']) != before_text:
            raise RuntimeError('Synthetic OCR changed during lifecycle operations')
        read_json(endpoint + '/revoke', 'POST', {'reason': 'Kết thúc kiểm thử triển khai; giữ bản ghi giả lập để kiểm toán'})
        files = json.loads((backup / 'storage-manifest.private.json').read_text(encoding='utf-8'))
        for item in files:
            if file_hash(ROOT / 'storage' / item['path']) != item['sha256']:
                raise RuntimeError('An existing original file changed')
        with psycopg.connect(**source_settings(), options='-c default_transaction_read_only=on') as conn:
            conn.execute("SET TIME ZONE 'UTC'")
            if fingerprint(conn, manifest['columns'], {doc_id}) != (manifest['document_count'], manifest['documents_sha256']):
                raise RuntimeError('Existing records changed during acceptance')
            raw_json, stored_sha, status, event_count = conn.execute('''SELECT d.ocr_json,d.sha256,d.status,
                (SELECT count(*) FROM document_lifecycle_events e WHERE e.document_id=d.id)
                FROM documents d WHERE d.id=%s''', (doc_id,)).fetchone()
            if not raw_json or stored_sha != sha256(original).hexdigest() or status != before_text[2] or event_count != 3:
                raise RuntimeError('Synthetic stored OCR/hash/audit mismatch')
        report.update(passed=True, real_ocr_passed=True, revoke_restore_passed=True,
            revoked_excluded_from_default_excel=True, excel_columns=7, phone_text_preserved=True,
            original_documents_preserved=manifest['document_count'], original_files_preserved=len(files),
            synthetic_final_state='revoked', synthetic_audit_events=3)
    except Exception as error:
        report['error_type'] = type(error).__name__
        if isinstance(error, RuntimeError):
            report['error_stage'] = str(error)
    finally:
        # Best-effort soft cleanup of ONLY the UUID this request created.
        # No physical cleanup or changes to an existing personnel decision.
        if doc_id and not report['passed']:
            try:
                current = read_json('/api/documents/' + doc_id)['document']
                if not current['revoked_at']:
                    read_json('/api/documents/' + doc_id + '/revoke', 'POST', {'reason': 'Giữ bản ghi giả lập đã thu hồi sau bài nghiệm thu chưa đạt'})
                report['synthetic_final_state'] = 'revoked'
            except Exception:
                report['synthetic_cleanup_needs_review'] = True
        write_json(report_path, report)
    print(json.dumps(report, indent=2))
    return 0 if report['passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
