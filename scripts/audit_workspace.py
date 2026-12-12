"""Read-only final evidence: baseline personnel/audit/images + typed live XLSX.

Takes a successful deployment report, excludes only its two retained synthetic
UUIDs from the old-data fingerprint. Never prints personnel/ENV/connection data.
"""
from pathlib import Path
from io import BytesIO
import argparse
import json
import urllib.request
import psycopg
import openpyxl
from backup_deployment import ROOT,source_settings,fingerprint,audit_fingerprint,file_hash,write_json


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deployment-report',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    for path in (args.deployment_report,args.report):
        if not path.resolve().is_relative_to((ROOT/'.cache').resolve()):parser.error('Private report path required')
    deployment=json.loads(args.deployment_report.read_text(encoding='utf-8-sig'))
    if deployment.get('status')!='SUCCESS':parser.error('Completed real deployment report required')
    backup=ROOT/deployment['backup'];manifest=json.loads((backup/'manifest.json').read_text(encoding='utf-8'))
    exclude={deployment['synthetic_document_id'],deployment['employee_synthetic_id']}
    result={'passed':False,'production_writes':False}
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with psycopg.connect(**source_settings(),options='-c default_transaction_read_only=on') as conn:
            conn.execute("SET TIME ZONE 'UTC'")
            assert fingerprint(conn,manifest['columns'],exclude)==(manifest['document_count'],manifest['documents_sha256'])
            assert audit_fingerprint(conn,exclude)==(manifest['audit_count'],manifest['audit_sha256'])
            result['server_version']=conn.execute('SHOW server_version').fetchone()[0]
            result['documents_now']=conn.execute('SELECT count(*) FROM documents').fetchone()[0]
            result['audit_events_now']=conn.execute('SELECT count(*) FROM document_lifecycle_events').fetchone()[0]
            result['revoked_now']=conn.execute('SELECT count(*) FROM documents WHERE revoked_at IS NOT NULL').fetchone()[0]
            result['old_documents_preserved']=manifest['document_count'];result['old_audit_preserved']=manifest['audit_count']
            for doc_id in exclude:
                row=conn.execute('SELECT ho_ten,revoked_at FROM documents WHERE id=%s',(doc_id,)).fetchone()
                assert row and row[0].startswith(('__DEPLOYMENT_TEST__','__WORKSPACE_TEST__')) and row[1]
            expected=dict(conn.execute("SELECT document_type,count(*) FROM documents WHERE revoked_at IS NULL AND classification_status='CONFIRMED' AND status IN ('SUCCESS','VERIFIED') GROUP BY document_type"))
            assert conn.execute('SELECT count(*) FROM ocr_schema_migrations WHERE version IN (1,2)').fetchone()[0]==2
        files=json.loads((backup/'storage-manifest.private.json').read_text(encoding='utf-8'))
        for item in files:
            assert file_hash(ROOT/'storage'/item['path'])==item['sha256']
        result['old_files_preserved']=len(files)
        with opener.open('http://192.168.2.188:8001/api/export.xlsx',timeout=20) as response:
            book=openpyxl.load_workbook(BytesIO(response.read()))
        assert book.sheetnames==['Bổ nhiệm','Điều chuyển','Nhân viên mới']
        assert list(book['Bổ nhiệm'].values)==[]
        for kind,name,columns in [('TRANSFER_DECISION','Điều chuyển',7),('NEW_EMPLOYEE','Nhân viên mới',4)]:
            sheet=book[name];assert sheet.max_column==columns and sheet.max_row==expected.get(kind,0)+1
            for row in list(sheet.iter_rows())[1:]:
                assert not any(str(c.value or '').startswith(('__WORKSPACE_TEST__','__DEPLOYMENT_TEST__')) for c in row)
                if kind=='TRANSFER_DECISION' and row[3].value:assert row[3].data_type=='s'
                if row[-1].value:assert row[-1].data_type=='d' and row[-1].number_format=='dd/mm/yyyy'
        result['excel_rows']={name:book[name].max_row-1 for name in ('Điều chuyển','Nhân viên mới')}
        book.close();result.update(passed=True,synthetic_records_retained_revoked=True,excel_sheets=3)
    except Exception as error:result['error_type']=type(error).__name__
    write_json(args.report,result);print(json.dumps(result,indent=2));return 0 if result['passed'] else 2


if __name__=='__main__':raise SystemExit(main())
