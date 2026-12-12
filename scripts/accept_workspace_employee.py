"""Real welcome OCR/API/XLSX acceptance using one explicitly synthetic poster.

Only a newly uploaded fake record may be edited/revoked. Existing records,
audit history and all originals are checked against the verified backup.
"""
from pathlib import Path
from io import BytesIO
from hashlib import sha256
from datetime import datetime
from uuid import uuid4
import argparse
import json
import urllib.request
import urllib.parse
import psycopg
import openpyxl
from PIL import Image,ImageDraw,ImageFont
from backup_deployment import ROOT,source_settings,fingerprint,audit_fingerprint,file_hash,write_json


def synthetic_poster(token):
    poster=Image.new('RGB',(1800,1000),'#087daf');draw=ImageDraw.Draw(poster)
    font=ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf',48)
    for x,y,line in [(70,70,'CHÀO MỪNG NHÂN SỰ MỚI'),(70,230,'Ngày gia nhập Tân Minh Nhân: 20/11/2026'),(70,320,'Ngày sinh: 01/01/1990'),(100,560,'ANH: Trần Minh Kiểm Thử'),(100,690,'Chức vụ: Kỹ sư QA - QC'),(70,900,token)]:
        draw.text((x,y),line,font=font,fill='white')
    draw.rounded_rectangle((60,500,1720,820),radius=20,outline='yellow',width=5)
    stream=BytesIO();poster.save(stream,format='PNG');poster.close()
    return stream.getvalue()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup',type=Path,required=True)
    parser.add_argument('--baseline-api-report',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--allow-synthetic-record',action='store_true',required=True)
    args=parser.parse_args()
    for path in (args.backup,args.report,args.baseline_api_report):
        if not path.resolve().is_relative_to((ROOT/'.cache').resolve()): parser.error('Private workspace paths required')
    manifest=json.loads((args.backup/'manifest.json').read_text(encoding='utf-8'))
    previous=json.loads(args.baseline_api_report.read_text(encoding='utf-8'))
    if not previous.get('passed') or not previous.get('synthetic_record_created'):parser.error('Successful transfer acceptance required')
    exclude={previous['synthetic_document_id']}
    report={'passed':False,'personnel_records_modified':False,'synthetic_record_created':False}
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def request(path,method='GET',body=None):
        req=urllib.request.Request('http://127.0.0.1:8001'+path,data=json.dumps(body).encode() if body is not None else None,method=method,headers={'Content-Type':'application/json','X-OCR-Action':'confirm'})
        with opener.open(req,timeout=100) as response:return response.read()
    def data(path,method='GET',body=None):return json.loads(request(path,method,body))
    doc_id=None
    try:
        token='__WORKSPACE_TEST__'+uuid4().hex
        original=synthetic_poster(token)
        boundary='OCRWorkspace'+uuid4().hex
        multipart=(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="synthetic-welcome.png"\r\nContent-Type: image/png\r\n\r\n'.encode()+original+f'\r\n--{boundary}--\r\n'.encode())
        req=urllib.request.Request('http://127.0.0.1:8001/api/documents',data=multipart,headers={'Content-Type':'multipart/form-data; boundary='+boundary},method='POST')
        with opener.open(req,timeout=100) as response:uploaded=json.load(response)
        if uploaded['duplicate']:raise RuntimeError('Unexpected duplicate synthetic poster')
        doc=uploaded['document'];doc_id=doc['id'];exclude.add(doc_id)
        report.update(synthetic_record_created=True,synthetic_document_id=doc_id,synthetic_token=token,real_ocr_status=doc['status'])
        if doc['document_type']!='NEW_EMPLOYEE' or set(doc['extracted_data'])!={'ho_ten','chuc_vu','ngay_gia_nhap'}:
            raise RuntimeError('Welcome type or fields mismatch')
        if not doc['ho_ten'] or not doc['chuc_vu'] or doc['ngay_gia_nhap']!='2026-11-20':
            raise RuntimeError('Real synthetic OCR missing field/joining date mismatch')
        reviews=doc['employee_information']['field_review']
        report['real_ocr_name_exact']=doc['ho_ten']=='Trần Minh Kiểm Thử'
        report['real_ocr_job_exact']=doc['chuc_vu']=='Kỹ sư QA - QC'
        for key,correct in [('ho_ten',report['real_ocr_name_exact']),('chuc_vu',report['real_ocr_job_exact'])]:
            if not correct and (doc['status']!='REVIEW' or not reviews[key]):
                raise RuntimeError('Incorrect synthetic OCR was not marked REVIEW')
        report['ocr_mismatches_flagged_review']=True
        if '1990' in doc['raw_text'] or doc['article1_text']:
            raise RuntimeError('Unnecessary welcome data retained')
        endpoint='/api/documents/'+doc_id
        region=doc['employee_information']['region']
        if not region['is_verified'] or doc['employee_information']['version'] not in ('employee-spatial-v2','employee-spatial-v3','employee-spatial-v4'):
            raise RuntimeError('Employee spatial OCR metadata missing')
        crop=request(endpoint+'/information-box')
        with Image.open(BytesIO(crop)) as image:
            l,t,r,b=region['bbox']
            if image.size!=(r-l,b-t):raise RuntimeError('Information box crop mismatch')
        report['information_box_api_passed']=True
        # Explicit correction of a fake OCR fixture, not an engine accuracy claim.
        edited=data(endpoint,'PATCH',{'ho_ten':token,'chuc_vu':'Kỹ sư QA - QC','ngay_gia_nhap':'2026-11-20'})['document']
        if edited['status']!='VERIFIED':raise RuntimeError('Welcome edit failed')
        book=openpyxl.load_workbook(BytesIO(request('/api/export.xlsx?q='+token)))
        sheet=book['Nhân viên mới']
        if book.sheetnames!=['Bổ nhiệm','Điều chuyển','Nhân viên mới'] or sheet.max_column!=4 or sheet.max_row!=2 or sheet['D2'].value!=datetime(2026,11,20):
            raise RuntimeError('Welcome XLSX mismatch')
        book.close()
        data(endpoint+'/revoke','POST',{'reason':'Kết thúc nghiệm thu poster giả lập; giữ ảnh và lịch sử'})
        book=openpyxl.load_workbook(BytesIO(request('/api/export.xlsx?q='+token)))
        if book['Nhân viên mới'].max_row!=1:raise RuntimeError('Revoked welcome exported')
        book.close()
        if request(endpoint+'/image')!=original:raise RuntimeError('Welcome original changed')
        with psycopg.connect(**source_settings(),options='-c default_transaction_read_only=on') as conn:
            conn.execute("SET TIME ZONE 'UTC'")
            if fingerprint(conn,manifest['columns'],exclude)!=(manifest['document_count'],manifest['documents_sha256']):raise RuntimeError('Original data changed')
            if audit_fingerprint(conn,exclude)!=(manifest['audit_count'],manifest['audit_sha256']):raise RuntimeError('Original audit changed')
            if conn.execute('SELECT sha256 FROM documents WHERE id=%s',(doc_id,)).fetchone()[0]!=sha256(original).hexdigest():raise RuntimeError('Welcome SHA mismatch')
        for item in json.loads((args.backup/'storage-manifest.private.json').read_text(encoding='utf-8')):
            if file_hash(ROOT/'storage'/item['path'])!=item['sha256']:raise RuntimeError('Original storage changed')
        report.update(passed=True,real_ocr_type_date_passed=True,manual_fixture_correction=True,excel_sheets=3,employee_columns=4,synthetic_final_state='revoked',original_documents_preserved=manifest['document_count'],original_files_preserved=manifest['storage_file_count'],audit_preserved=True)
    except Exception as error:
        report['error_type']=type(error).__name__
        if isinstance(error,RuntimeError):report['error_stage']=str(error)
    finally:
        if doc_id and not report['passed']:
            try:
                if not data('/api/documents/'+doc_id)['document']['revoked_at']:
                    data('/api/documents/'+doc_id+'/revoke','POST',{'reason':'Giữ bản ghi giả lập thu hồi sau nghiệm thu chưa đạt'})
            except Exception:report['synthetic_cleanup_needs_review']=True
        write_json(args.report,report)
    print(json.dumps(report,indent=2));return 0 if report['passed'] else 2


if __name__=='__main__':raise SystemExit(main())
