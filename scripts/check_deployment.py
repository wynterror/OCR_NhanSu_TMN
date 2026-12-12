"""Read-only before/after checks against a PG17-verified deployment backup.

The after phase probes lifecycle endpoints only with a nonexistent UUID.
Never uploads, revokes, restores or edits an existing live decision.
"""
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from xml.etree import ElementTree as ET
import argparse
import json
import sys
import urllib.error
import urllib.request

import openpyxl
import psycopg

from backup_deployment import ROOT, file_hash, fingerprint, audit_fingerprint, source_settings, write_json


def check(backup, phase, base_url, synthetic_id=None,read_only=False):
    manifest = json.loads((backup / 'manifest.json').read_text(encoding='utf-8'))
    verified = manifest.get('restore_postgresql17')
    if not manifest.get('backup_complete') or not isinstance(verified, dict) or not verified.get('passed') or not verified.get('migration_passed'):
        raise RuntimeError('Backup restore/migration PostgreSQL17 has not passed')
    private = (ROOT / verified['private_report']).resolve()
    if not private.is_relative_to((ROOT / '.cache').resolve()):
        raise RuntimeError('Invalid private test report path')
    summary = json.loads((private / 'summary.json').read_text(encoding='utf-8'))
    suites = ET.parse(private / 'pytest.xml').getroot().findall('testsuite')
    counts = {key: sum(int(item.get(key, '0')) for item in suites) for key in ('tests', 'failures', 'errors', 'skipped')}
    if not (summary.get('pg17_restore_passed') and summary.get('pg17_migration_passed') and summary.get('private_container_stopped')):
        raise RuntimeError('Private PG17 verification did not complete safely')
    if counts['tests'] < 91 or any(counts[key] for key in ('failures', 'errors', 'skipped')):
        raise RuntimeError('Private PG17 JUnit did not fully pass')
    if file_hash(backup / 'database.dump') != manifest['database_dump_sha256']:
        raise RuntimeError('Backup archive checksum mismatch')
    files = json.loads((backup / 'storage-manifest.private.json').read_text(encoding='utf-8'))
    for item in files:
        for root in (ROOT / 'storage', backup / 'storage'):
            path = (root / item['path']).resolve()
            if not path.is_relative_to(root.resolve()) or not path.is_file() or file_hash(path) != item['sha256']:
                raise RuntimeError('Original or backed-up storage checksum changed')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def request(path, method='GET', body=None, headers=None):
        req = urllib.request.Request(base_url.rstrip('/') + path,
            data=json.dumps(body).encode() if body is not None else None,
            method=method, headers=headers or {})
        try:
            with opener.open(req, timeout=20) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()
    def get_json(path):
        status, payload = request(path)
        if status != 200:
            raise RuntimeError('HTTP read-only verification failed: ' + path.split('?')[0])
        return json.loads(payload)
    health = get_json('/api/health')
    if health.get('database') != 'postgresql:ok' or health.get('ocr') != 'ready':
        raise RuntimeError('Application health is not ready')
    report = {'phase': phase, 'base_url': base_url, 'backup_validated_pg17': True,
              'production_record_writes': False, 'health': health, 'pg17_test_counts': counts}
    with psycopg.connect(**source_settings(), options='-c default_transaction_read_only=on') as connection:
        connection.execute("SET TIME ZONE 'UTC'")
        if fingerprint(connection, manifest['columns'], {synthetic_id} if synthetic_id else ()) != (manifest['document_count'], manifest['documents_sha256']):
            raise RuntimeError('Live decisions differ from backup; reconcile or make a new verified backup before proceeding')
        if 'audit_count' in manifest and audit_fingerprint(connection, {synthetic_id} if synthetic_id else ()) != (manifest['audit_count'], manifest['audit_sha256']):
            raise RuntimeError('Existing lifecycle audit differs from backup')
        if 'grade_audit_count' in manifest and audit_fingerprint(connection, grade=True) != (manifest['grade_audit_count'], manifest['grade_audit_sha256']):
            raise RuntimeError('Existing grade audit differs from backup')
        version = connection.execute('SHOW server_version').fetchone()[0]
        if not version.startswith('17.'):
            raise RuntimeError('Unexpected live PostgreSQL major')
        report.update(server_version=version, original_documents_preserved=manifest['document_count'], original_files_preserved=len(files))
        records = list(connection.execute('SELECT id, image_path, sha256, revoked_at FROM documents ORDER BY id'))
        original_records = [row for row in records if str(row[0]) != synthetic_id]
        for document_id, path, digest, _ in records:
            status, image = request(f'/api/documents/{document_id}/image')
            from hashlib import sha256
            if status != 200 or sha256(image).hexdigest() != digest:
                raise RuntimeError('Served original differs from backup')
        if phase == 'after':
            if connection.execute('SELECT count(*) FROM ocr_schema_migrations WHERE version IN (1,2,3)').fetchone()[0] != 3:
                raise RuntimeError('Workspace migration versions missing')
            types = dict(connection.execute("SELECT column_name,data_type FROM information_schema.columns WHERE table_schema='public' AND table_name='documents'"))
            if any(types.get(key) != value for key, value in {'revoked_at': 'timestamp with time zone', 'revoked_reason': 'text', 'revoked_by': 'character varying'}.items()):
                raise RuntimeError('Lifecycle schema types do not match')
            if synthetic_id:
                synthetic = connection.execute('SELECT ho_ten,revoked_at FROM documents WHERE id=%s', (synthetic_id,)).fetchone()
                if not synthetic or not synthetic[0].startswith('__DEPLOYMENT_TEST__') or synthetic[1] is None:
                    raise RuntimeError('Expected synthetic record is not safely revoked')
            schema = get_json('/openapi.json')
            for action in ('revoke', 'restore'):
                if f'/api/documents/{{doc_id}}/{action}' not in schema['paths']:
                    raise RuntimeError('New lifecycle endpoint missing from deployment')
            expected_ids = {str(row[0]) for row in original_records}
            active_ids = {str(row[0]) for row in original_records if row[3] is None}
            revoked_ids = expected_ids - active_ids
            for state in ('active', 'revoked', 'all'):
                data = get_json('/api/documents?limit=1000&state=' + state)
                wanted = (revoked_ids | ({synthetic_id} if synthetic_id else set())) if state == 'revoked' else active_ids if state == 'active' else (expected_ids | ({synthetic_id} if synthetic_id else set()))
                if {item['id'] for item in data['documents']} != wanted or data['total'] != len(wanted) or data['active_count'] != len(active_ids):
                    raise RuntimeError('Live filter/count verification failed')
            absent = uuid4()
            for action, body in (() if read_only else (('revoke', {'reason': 'Smoke test UUID không tồn tại'}), ('restore', {}))):
                status, _ = request(f'/api/documents/{absent}/{action}', 'POST', body,
                    {'Content-Type': 'application/json', 'X-OCR-Action': 'confirm'})
                if status != 404:
                    raise RuntimeError('Nonexistent UUID lifecycle smoke did not return404')
            status, archive = request('/api/export.xlsx')
            if status != 200:
                raise RuntimeError('Live Excel export failed')
            workbook = openpyxl.load_workbook(BytesIO(archive))
            try:
                from app.excel import APPOINTMENT_HEADERS, CONCURRENT_HEADERS, HEADERS, EMPLOYEE_HEADERS, LEGACY_EMPLOYEE_HEADERS, TRANSFER_HEADERS, WORKSPACE_SHEETS
                live_version = tuple(int(part) for part in str(health.get('version', '0')).split('.') if part.isdigit())
                # Kiêm nhiệm (4th sheet, migration 7) exists from v0.6.0; older apps export 3 sheets.
                concurrent_enabled = live_version >= (0, 6, 0)
                expected_sheets = list(WORKSPACE_SHEETS) if concurrent_enabled else list(WORKSPACE_SHEETS[:3])
                if workbook.sheetnames != expected_sheets:
                    raise RuntimeError('Live workspace sheet order mismatch')
                # v0.6.5 widens Điều chuyển to 9 columns (current role, email); older apps export 7.
                transfer_wide = live_version >= (0, 6, 5)
                transfer_headers = TRANSFER_HEADERS if transfer_wide else HEADERS
                # v0.6.7 widens Nhân viên mới to 11 columns (biography); older apps export 5.
                employee_wide = live_version >= (0, 6, 7)
                employee_headers = EMPLOYEE_HEADERS if employee_wide else LEGACY_EMPLOYEE_HEADERS
                schemas = [('TRANSFER_DECISION','Điều chuyển',transfer_headers,(6,),7 if transfer_wide else 3),
                           ('NEW_EMPLOYEE','Nhân viên mới',employee_headers,(3,5,9) if employee_wide else (3,),10 if employee_wide else None)]
                appointments_enabled = health.get('version') not in ('0.4.5', '0.4.4', '0.4.3', '0.4.2', '0.4.1', '0.4.0')
                legacy_appointment_number = health.get('version') == '0.5.0'
                appointment_headers = (['STT', 'SỐ QUYẾT ĐỊNH', *APPOINTMENT_HEADERS[1:]]
                                       if legacy_appointment_number else APPOINTMENT_HEADERS)
                if appointments_enabled:
                    if any(types.get(key) != 'date' for key in ('ngay_ky', 'ngay_hieu_luc')) or not connection.execute('SELECT 1 FROM ocr_schema_migrations WHERE version=6').fetchone():
                        raise RuntimeError('Appointment migration missing')
                    offset = int(legacy_appointment_number)
                    schemas.append(('APPOINTMENT_DECISION','Bổ nhiệm',appointment_headers,(5+offset,6+offset),7+offset))
                elif workbook['Bổ nhiệm']['A1'].value is not None:
                    raise RuntimeError('Unexpected data in legacy appointment sheet')
                if concurrent_enabled:
                    if types.get('chuc_vu_kiem_nhiem') != 'character varying' or types.get('cong_trinh_kiem_nhiem') != 'text' \
                            or not connection.execute('SELECT 1 FROM ocr_schema_migrations WHERE version=7').fetchone():
                        raise RuntimeError('Concurrent-appointment migration missing')
                    # v0.6.1 adds EMAIL (migration 8); v0.6.0 exported the first 8 columns.
                    email_enabled = live_version >= (0, 6, 1)
                    if email_enabled and (types.get('email') != 'character varying'
                            or not connection.execute('SELECT 1 FROM ocr_schema_migrations WHERE version=8').fetchone()):
                        raise RuntimeError('Concurrent-appointment email migration missing')
                    concurrent_headers = CONCURRENT_HEADERS if email_enabled else CONCURRENT_HEADERS[:8]
                    schemas.append(('CONCURRENT_APPOINTMENT_DECISION', 'Kiêm nhiệm', concurrent_headers, (6,), 7))
                if employee_wide:
                    # Migration 11: immutable export snapshots; any stored file must match its SHA-256.
                    if connection.execute('SELECT count(*) FROM ocr_schema_migrations WHERE version=11').fetchone()[0] != 1 \
                            or connection.execute("SELECT count(*) FROM pg_trigger WHERE tgname='ocr_export_snapshot_immutable' AND NOT tgisinternal").fetchone()[0] != 1:
                        raise RuntimeError('Export-snapshot migration missing or incorrect')
                    if connection.execute("SELECT count(*) FROM document_export_batches WHERE workbook IS NOT NULL AND (workbook_sha256 IS NULL OR encode(sha256(workbook),'hex') <> workbook_sha256)").fetchone()[0]:
                        raise RuntimeError('Export snapshot does not match its checksum')
                for kind, name, headers, date_columns, phone_column in schemas:
                    sheet = workbook[name]
                    query = """SELECT count(*) FROM documents WHERE revoked_at IS NULL AND classification_status='CONFIRMED'
                        AND status IN ('SUCCESS','VERIFIED') AND document_type=%s"""
                    if kind == 'NEW_EMPLOYEE':
                        query += " AND grade_status='CONFIRMED' AND cap_bac IS NOT NULL"
                    if kind == 'APPOINTMENT_DECISION':
                        query += """ AND ho_ten <> '' AND chuc_vu_moi <> ''
                            AND ngay_hieu_luc IS NOT NULL AND cap_bac IS NOT NULL"""
                        # Signing date is required for export only before v0.5.8.
                        version = tuple(int(part) for part in str(health.get('version', '0')).split('.') if part.isdigit())
                        if version < (0, 5, 8):
                            query += " AND ngay_ky IS NOT NULL"
                        if legacy_appointment_number:
                            query += " AND so_quyet_dinh <> ''"
                    if kind == 'CONCURRENT_APPOINTMENT_DECISION':
                        query += """ AND ho_ten <> '' AND chuc_vu <> '' AND coalesce(chuc_vu_kiem_nhiem, '') <> ''
                            AND coalesce(cong_trinh_kiem_nhiem, '') <> '' AND ngay_hieu_luc IS NOT NULL"""
                    expected_count = connection.execute(query, (kind,)).fetchone()[0]
                    if sheet.max_column != len(headers) or [cell.value for cell in sheet[1]] != headers or sheet.max_row != expected_count + 1:
                        raise RuntimeError('Live typed Excel headers/eligible rows mismatch')
                    for row in sheet.iter_rows(min_row=2):
                        for date_column in date_columns:
                            cell = row[date_column]
                            if cell.value and (cell.data_type != 'd' or cell.number_format != 'dd/mm/yyyy'):
                                raise RuntimeError('Live XLSX date is not a formatted native date')
                        if phone_column is not None and row[phone_column].value and row[phone_column].data_type != 's':
                            raise RuntimeError('Phone is not text in live XLSX')
            finally:
                workbook.close()
            report.update(migration_version=connection.execute('SELECT max(version) FROM ocr_schema_migrations').fetchone()[0], filters_passed=True, synthetic_document_id=synthetic_id,
                          nonexistent_uuid_smoke_passed=None if read_only else True,nonexistent_uuid_smoke_skipped=read_only,live_http_reads_only=read_only, excel_columns=[len(appointment_headers) if appointments_enabled else 0,len(transfer_headers),len(employee_headers)]+([len(concurrent_headers)] if concurrent_enabled else []), excel_sheets=len(expected_sheets), existing_audit_preserved=True)
    report['passed'] = True
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup', type=Path, required=True)
    parser.add_argument('--phase', choices=('before', 'after'), required=True)
    parser.add_argument('--base-url', default='http://127.0.0.1:8001')
    parser.add_argument('--synthetic-id')
    parser.add_argument('--read-only',action='store_true')
    args = parser.parse_args()
    backup = args.backup.resolve()
    if not backup.is_relative_to((ROOT / '.cache').resolve()):
        parser.error('Backup must stay in workspace .cache')
    sys.path.insert(0, str(ROOT))
    report_path = ROOT / '.cache' / ('deployment-check-' + args.phase + '-' + uuid4().hex + '.json')
    try:
        report = check(backup, args.phase, args.base_url, args.synthetic_id,args.read_only)
    except Exception as error:
        report = {'phase': args.phase, 'passed': False, 'error_type': type(error).__name__}
        if isinstance(error, RuntimeError):
            report['error_stage'] = str(error)
    write_json(report_path, report)
    print('Deployment check report:', report_path.relative_to(ROOT))
    print(json.dumps(report, indent=2))
    return 0 if report.get('passed') else 2


if __name__ == '__main__':
    raise SystemExit(main())
