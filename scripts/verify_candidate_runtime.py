"""Real Linux API/OCR/lifecycle/XLSX on a NEW private PG17, never production.

Candidate shares only the private PostgreSQL loopback namespace. No ports,
production networks, DB or storage. An opt-in full poster mounts one test file
read-only, leaving the Data directory outside the container.
Retain stopped private containers/volume and a sanitized immutable proof.
"""
from pathlib import Path
from uuid import uuid4
import argparse,base64,json,os,secrets,shutil,subprocess,time,sys
from io import BytesIO
from datetime import datetime
import openpyxl
from hashlib import sha256
from backup_deployment import ROOT,FLAGS,write_json
from check_readiness import source_digest
from verify_postgres17_backup import private_probe_label_arguments,same_docker_mount_source

APPOINTMENT_LABELS = ROOT / '.cache' / 'v050-appointment-ground-truth.private.json'
POSTER_LABELS = ROOT / '.cache' / 'v066-employee' / 'ground_truth.private.json'
APPOINTMENT_FIXTURES = ('bo_nhiem_1.jpg', 'bo_nhiem_2.jpg')

def package_digest(root):
    paths=list((root/'app').rglob('*.py'))+list((root/'app').rglob('*.json'))
    paths+=list((root/'static').rglob('*'))+list((root/'ocr_models').rglob('*'))+[root/'requirements.txt']
    digest=sha256()
    for p in sorted((p for p in paths if p.is_file()),key=lambda p:p.relative_to(root).as_posix()):
        digest.update(p.relative_to(root).as_posix().encode()+b'\0'+sha256(p.read_bytes()).hexdigest().encode()+b'\n')
    return digest.hexdigest()


PROGRAM=r'''import os,sys,json,time,subprocess,urllib.request,urllib.error,uuid,hashlib,base64
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageDraw,ImageFont
from sqlalchemy.engine import make_url
from sqlalchemy import text
from app.db import engine
root=Path('/app')
paths=list((root/'app').rglob('*.py'))+list((root/'app').rglob('*.json'))+list((root/'static').rglob('*'))+list((root/'ocr_models').rglob('*'))+[root/'requirements.txt']
digest=hashlib.sha256()
for p in sorted((p for p in paths if p.is_file()),key=lambda p:p.relative_to(root).as_posix()):digest.update(p.relative_to(root).as_posix().encode()+b'\0'+hashlib.sha256(p.read_bytes()).hexdigest().encode()+b'\n')
assert digest.hexdigest()==os.environ['OCR_PRIVATE_PACKAGE_SHA']
marker=os.environ['OCR_PRIVATE_RUN_ID'];url=make_url(os.environ['DATABASE_URL'])
assert url.host=='127.0.0.1' and url.port==15432 and url.database=='ocr_candidate_'+marker
with engine.connect() as conn:
 assert conn.execute(text('SELECT current_database(),inet_server_port()')).one()==(url.database,15432)
 assert conn.scalar(text("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'"))==0
server=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','18000','--no-access-log'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
result={'passed':False,'production_writes':False,'private_database_verified':True,'package_source_verified':True,'package_sha256':digest.hexdigest()}
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}));base='http://127.0.0.1:18000'
def request(path,method='GET',body=None,content_type='application/json',headers=None):
 data=json.dumps(body).encode() if isinstance(body,dict) else body
 req=urllib.request.Request(base+path,data=data,method=method,headers={'Content-Type':content_type,'X-OCR-Action':'confirm',**(headers or {})})
 with opener.open(req,timeout=95) as response:return response.read()
def api(path,method='GET',body=None):return json.loads(request(path,method,body))
def fixture(employee):
 image=Image.new('RGB',(1900,1100),'#087daf' if employee else 'white');draw=ImageDraw.Draw(image);font=ImageFont.truetype('/test-font.ttf',40)
 if employee:
  font=ImageFont.truetype('/grade-test-font.ttf',44)
  lines=[(70,70,'CHÀO MỪNG NHÂN SỰ MỚI'),(70,230,'Ngày gia nhập: 20/11/2026'),(70,330,'Ngày sinh: 01/01/1990'),(100,580,'ANH: Trần Minh Kiểm Thử'),(100,710,'CHỨC VỤ: NHÂN VIÊN QA - QC')]
  draw.rounded_rectangle((60,500,1800,850),radius=20,outline='yellow',width=5)
 else:
  lines=[(70,70+i*90,s) for i,s in enumerate(['QUYẾT ĐỊNH KIỂM THỬ','Điều 1. Điều chuyển đối với ông Nhân Sự Kiểm Thử,','sinh ngày 01/01/1990, là Kỹ sư tại công trình Dự Án A,','nay đến làm Chỉ huy trưởng tại công trình Dự Án B','kể từ ngày 23/11/2026.','SĐT: 0901 234 567','Điều 2. Tổ chức thực hiện.','Điều 3. Trách nhiệm thi hành.'])]
 for x,y,line in lines:draw.text((x,y),line,font=font,fill='white' if employee else 'black')
 stream=BytesIO();image.save(stream,format='PNG');image.close();return stream.getvalue()
def upload(raw,filename='private-synthetic.png',mime='image/png'):
 boundary='Candidate'+uuid.uuid4().hex
 data=(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: {mime}\r\n\r\n'.encode()+raw+f'\r\n--{boundary}--\r\n'.encode())
 return json.loads(request('/api/documents','POST',data,'multipart/form-data; boundary='+boundary))
try:
 deadline=time.monotonic()+40
 while True:
  try:
   health=api('/api/health');break
  except Exception:
   if time.monotonic()>deadline:raise RuntimeError('Private app health timeout')
   time.sleep(.3)
 assert health['version']=='0.6.10' and health['ocr_runtime']['verified']
 result['ocr_runtime_fingerprint']=health['ocr_runtime']['fingerprint']
 transfer=fixture(False);welcome=fixture(True)
 first=upload(transfer)['document'];second=upload(welcome)['document']
 assert first['document_type']=='TRANSFER_DECISION' and second['document_type']=='NEW_EMPLOYEE'
 assert first['ngay_dieu_chuyen']=='2026-11-23' and first['so_dien_thoai']=='0901234567'
 assert set(second['extracted_data'])=={'ho_ten','chuc_vu','ngay_gia_nhap','ngay_sinh','chuyen_nganh','kinh_nghiem','cong_trinh_hien_tai','ngay_bat_dau_cong_tac','so_dien_thoai'} and second['ngay_gia_nhap']=='2026-11-20'
 # v0.6.6: the birth date has its own field and never becomes the joining date; nothing else is invented.
 assert second['ngay_sinh']=='1990-01-01' and not any(second[k] for k in ('chuyen_nganh','kinh_nghiem','cong_trinh_hien_tai','ngay_bat_dau_cong_tac','so_dien_thoai'))
 assert second['employee_information']['version']=='employee-spatial-v4'
 for key,expected in [('ho_ten','Trần Minh Kiểm Thử'),('chuc_vu','Nhân viên QA - QC')]:
  if second[key]!=expected:assert second['status']=='REVIEW' and second['employee_information']['field_review'][key]
 crop=request(second['information_box_url']);assert crop.startswith(b'\x89PNG')
 t='/api/documents/'+first['id'];e='/api/documents/'+second['id']
 api(t,'PATCH',{'ho_ten':'__PRIVATE_TRANSFER__','chuc_vu':'Kỹ sư','so_dien_thoai':'0901234567','cong_trinh_hien_tai':'A','cong_trinh_dieu_chuyen':'B','ngay_dieu_chuyen':'2026-11-23'})
 draft=api(e,'PATCH',{'ho_ten':'__PRIVATE_EMPLOYEE__','chuc_vu':'Nhân viên QA - QC','ngay_gia_nhap':'2026-11-20'})['document']
 assert second['chuc_vu']=='Nhân viên QA - QC' and second['cap_bac']=='5' and second['grade_status']=='SUGGESTED'
 result['synthetic_qa_grade_on_upload']=True
 assert draft['cap_bac']=='5' and draft['grade_status']=='SUGGESTED' and draft['status']=='REVIEW'
 suggestion=api('/api/employee-grade/suggest','POST',{'chuc_vu':'Nhân viên QA - QC'})
 assert suggestion['cap_bac']=='5' and suggestion['grade_status']=='SUGGESTED'
 confirmed=api(e,'PATCH',{'grade':{'cap_bac':'5','confirm':'suggestion'}})['document']
 assert confirmed['grade_status']=='CONFIRMED' and confirmed['status']=='VERIFIED'
 manual=api(e,'PATCH',{'grade':{'cap_bac':'3B','confirm':'manual'}})['document']
 assert manual['grade_source']=='MANUAL' and manual['grade_status']=='CONFIRMED'
 edited=api(e,'PATCH',{'chuc_vu':'Chuyên viên QA - QC'})['document']
 assert edited['cap_bac']=='3B' and edited['grade_source']=='MANUAL' and edited['grade_status']=='REVIEW'
 confirmed=api(e,'PATCH',{'grade':{'cap_bac':'3B','confirm':'manual'}})['document']
 assert confirmed['grade_status']=='CONFIRMED' and len(api(e)['document']['grade_history'])==4
 workbook=request('/api/export.xlsx')
 api(t+'/revoke','POST',{'reason':'Private integration test'})
 duplicate=upload(transfer);assert duplicate['duplicate'] and duplicate['document']['revoked_at'] and duplicate['document']['id']==first['id']
 assert first['id'] not in {d['id'] for d in api('/api/documents')['documents']}
 assert api('/api/documents?state=revoked')['total']==1
 try:api(t,'PATCH',{'ho_ten':'forbidden'});raise AssertionError('Revoked record was editable')
 except urllib.error.HTTPError as error:assert error.code==409
 api(t+'/restore','POST',{});assert not api(t)['document']['revoked_at']
 api(t+'/revoke','POST',{'reason':'Private final state'})
 api(e+'/revoke','POST',{'reason':'Private final state'})
 assert request(t+'/image')==transfer and request(e+'/image')==welcome
 with engine.connect() as conn:
  assert conn.scalar(text('SELECT count(*) FROM documents'))==2
  assert conn.scalar(text('SELECT count(*) FROM document_lifecycle_events'))==4
  hashes=set(conn.execute(text('SELECT sha256 FROM documents')).scalars())
  assert hashes=={hashlib.sha256(transfer).hexdigest(),hashlib.sha256(welcome).hexdigest()}
 result.update(passed=True,real_linux_ocr=True,private_api_lifecycle_duplicate_passed=True,originals_preserved=True,employee_crop_passed=True,grade_confirmation_audit_passed=True,grade_manual_override_preserved=True,
  workbook_base64=base64.b64encode(workbook).decode(),revoked_workbook_base64=base64.b64encode(request('/api/export.xlsx')).decode())
 revoked=api('/api/documents?state=revoked')
 assert revoked['permissions']['permanent_delete'] is True
 selected=next(row for row in revoked['documents'] if row['id']==first['id'])
 confirmation={'confirmation':'XÓA VĨNH VIỄN','revoked_at':selected['revoked_at']}
 intent={'Origin':base,'X-OCR-Action':'permanent-delete'}
 removed=json.loads(request(t+'/permanent','DELETE',confirmation,headers=intent))
 assert removed['document_id']==first['id'] and removed['cleanup_status']=='DELETED'
 assert api('/api/permanent-deletions/'+first['id'])==removed
 try:request(t+'/image');raise AssertionError('Deleted original still accessible')
 except urllib.error.HTTPError as error:assert error.code==404
 assert request(e+'/image')==welcome and api('/api/documents?state=revoked')['total']==1
 with engine.connect() as conn:
  assert conn.execute(text('SELECT actor_id,cleanup_status FROM document_permanent_deletions')).one()==('ANONYMOUS_LAN','DELETED')
  assert conn.scalar(text('SELECT count(*) FROM documents'))==1
 result['private_api_permanent_delete_passed']=True
 bulk=[]
 for suffix in (b'private-batch-a',b'private-batch-b'):
  raw=transfer+suffix
  item=upload(raw)['document']
  revoked=api('/api/documents/'+item['id']+'/revoke','POST',{'reason':'Private bulk test'})['document']
  bulk.append({'id':item['id'],'revoked_at':revoked['revoked_at']})
 batches='/api/permanent-deletions/batches'
 preview=json.loads(request(batches+'/preview','POST',{'items':bulk},headers=intent))
 assert preview['count']==preview['estimated_images']==2
 assert set(preview['document_ids'])=={item['id'] for item in bulk}
 endpoint=batches+'/'+preview['batch_id']
 commit=lambda:json.loads(request(endpoint+'/commit','POST',{'confirmation':'XÓA VĨNH VIỄN'},headers=intent))
 outcome=commit()
 assert (outcome['deleted'],outcome['failed'],outcome['pending'])==(2,0,0)
 assert commit()==api(endpoint)==outcome
 assert request(e+'/image')==welcome
 with engine.connect() as conn:
  assert conn.scalar(text('SELECT count(*) FROM documents'))==1
  assert conn.scalar(text("SELECT count(*) FROM document_permanent_deletions WHERE cleanup_status='DELETED'"))==3
 result['private_api_bulk_delete_passed']=True
 if Path('/poster.jpg').is_file():
  raw=Path('/poster.jpg').read_bytes()
  boundary='Poster'+uuid.uuid4().hex
  body=(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="poster.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode()+raw+f'\r\n--{boundary}--\r\n'.encode())
  poster=json.loads(request('/api/documents','POST',body,'multipart/form-data; boundary='+boundary))['document']
  assert poster['document_type']=='NEW_EMPLOYEE' and poster['ocr_status']=='REVIEW'
  fields=poster['extracted_data']
  # Expected values come from private reviewed labels under .cache (never in Git).
  truth=json.loads(Path('/poster-ground-truth.json').read_text(encoding='utf-8'))['samples']['chao_mung_5.jpg']
  assert fields['ho_ten'] in (None,truth['ho_ten'])
  assert fields['chuc_vu']=='Chỉ huy trưởng' and fields['ngay_gia_nhap'] is None
  # "từ ngày" after the place of work is a work-start date, not the company joining date.
  assert fields['ngay_bat_dau_cong_tac']==truth['ngay_bat_dau_cong_tac'] and fields['ngay_sinh']==truth['ngay_sinh']
  assert fields['so_dien_thoai']==''.join(ch for ch in truth['so_dien_thoai'] if ch.isdigit())
  assert poster['cap_bac']=='2D' and poster['grade_status']=='SUGGESTED' and poster['review_required']
  region=poster['employee_information']['region']
  assert region['detection_method']=='prominent_lines' and region['is_verified']
  assert request('/api/documents/'+poster['id']+'/image')==raw
  with Image.open(BytesIO(request(poster['information_box_url']))) as crop:
   l,t,r,b=region['bbox'];assert crop.size==(r-l,b-t)
  result['real_prominent_poster_api_passed']=True
  result['real_prominent_poster_sha256']=hashlib.sha256(raw).hexdigest()
 if Path('/blue-poster.png').is_file() and Path('/yellow-poster.png').is_file():
  for color,method,expected_title,expected_grade in (
   ('blue','yellow_border','Nhân viên giám sát','5'),
   ('yellow','yellow_fill_white_border','Chỉ huy phó cơ điện','3A'),
  ):
   name=color+'-poster.png'
   raw=Path('/'+name).read_bytes()
   record=upload(raw,name)['document']
   assert record['document_type']=='NEW_EMPLOYEE' and record['chuc_vu']==expected_title
   assert record['cap_bac']==expected_grade
   assert record['grade_status']==('SUGGESTED' if expected_grade else 'REVIEW')
   region=record['employee_information']['region']
   assert region['detection_method']==method and region['is_verified']
   with Image.open(BytesIO(request(record['information_box_url']))) as crop:
    l,t,r,b=region['bbox'];assert crop.size==(r-l,b-t)
   assert request('/api/documents/'+record['id']+'/image')==raw
   result['real_'+color+'_poster_api_passed']=True
 labels_path=Path('/appointment-ground-truth.json')
 if labels_path.is_file():
  reviewed=json.loads(labels_path.read_bytes())
  assert reviewed['version']==2
  ids=set(); review_headers=0; signing_read={}
  for filename in ('bo_nhiem_1.jpg','bo_nhiem_2.jpg'):
   raw=Path('/'+filename).read_bytes(); case=reviewed['samples'][filename]; source=case['SOURCE_TEXT']
   assert hashlib.sha256(raw).hexdigest()==case['sha256']
   doc=upload(raw,filename,'image/jpeg')['document']; endpoint='/api/documents/'+doc['id'];ids.add(doc['id'])
   assert doc['document_type']=='APPOINTMENT_DECISION' and doc['classification_status']=='CONFIRMED'
   for key in ('ho_ten','chuc_vu_cu','chuc_vu_moi','cap_bac','so_dien_thoai','ngay_hieu_luc'):
    assert doc[key]==source[key], filename+' '+key
   assert doc['article1_text'].startswith('Điều 1.')
   assert 'Điều 2' not in doc['article1_text'] and 'Email' not in doc['article1_text'] and '@' not in doc['raw_text']
   assert 'so_quyet_dinh' not in doc and 'so_quyet_dinh' not in doc['extracted_data']
   assert not any('số quyết định' in warning for warning in doc['warnings'])
   # v0.5.8: the signing date is optional. A value is kept only when OCR read
   # it confidently; handwritten digits stay empty and never block the record.
   assert doc['ngay_ky'] in (None,source['ngay_ky']), filename+' ngay_ky'
   assert not any('ngày ký' in warning for warning in doc['warnings'])
   assert doc['status']==('REVIEW' if doc['warnings'] else 'SUCCESS'), filename+' status'
   signing_read[filename]=doc['ngay_ky'] is not None
   if doc['ngay_ky'] is None:review_headers+=1
   assert request(endpoint+'/image')==raw
   # The reviewer saves without entering a signing date.
   saved=api(endpoint,'PATCH',{'ho_ten':doc['ho_ten']})['document']
   assert saved['status']=='VERIFIED' and saved['cap_bac']==source['cap_bac'] and saved['ngay_hieu_luc']==doc['ngay_hieu_luc']
   assert saved['ho_ten']==doc['ho_ten'] and saved['ngay_ky']==doc['ngay_ky']
   duplicate=upload(raw,filename,'image/jpeg');assert duplicate['duplicate'] and duplicate['document']['id']==doc['id']
   assert duplicate['document']['ngay_ky']==doc['ngay_ky']
  rows=api('/api/documents?document_type=APPOINTMENT_DECISION');assert {row['id'] for row in rows['documents']}==ids
  result['real_appointment_samples_passed']=True
  result['appointment_ground_truth_sha256']=hashlib.sha256(labels_path.read_bytes()).hexdigest()
  result['appointment_signing_unread']=review_headers
  result['appointment_signing_read']=signing_read
  result['appointment_workbook_base64']=base64.b64encode(request('/api/export.xlsx')).decode()
except Exception as error:
 result['passed']=False
 result['error_type']=type(error).__name__
 result['error_line']=__import__('traceback').extract_tb(error.__traceback__)[-1].lineno
finally:
 server.terminate()
 try:server.wait(8)
 except subprocess.TimeoutExpired:server.kill();server.wait(5)
 engine.dispose()
print(json.dumps(result))
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--image',required=True);parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--prominent-poster',action='store_true',help='Opt in to the full chao_mung_5.jpg fixture')
    parser.add_argument('--employee-regressions',action='store_true',help='Opt in to the real blue and yellow boxed posters')
    parser.add_argument('--appointments',action='store_true',help='Opt in to both full Appointment decision fixtures')
    args=parser.parse_args()
    sys.path.insert(0, str(ROOT))
    if not args.report.resolve().is_relative_to((ROOT/'.cache').resolve()):parser.error('Private report path required')
    fixtures={}
    if args.prominent_poster:fixtures['/poster.jpg']='chao_mung_5.jpg'
    if args.employee_regressions:
        fixtures.update({'/blue-poster.png':'chao_mung_4.png','/yellow-poster.png':'chao_mung_6.png'})
    if args.appointments:
        fixtures.update({f'/{filename}':filename for filename in APPOINTMENT_FIXTURES})
    fixtures={target:(ROOT/'Data'/name).resolve() for target,name in fixtures.items()}
    poster_mount=[]
    for target,source in fixtures.items():
        if not source.is_relative_to((ROOT/'Data').resolve()) or not source.is_file():
            parser.error('Original full poster in Data is required')
        poster_mount.extend(('--mount','type=bind,source='+str(source)+',target='+target+',readonly'))
    if args.prominent_poster:
        poster_labels = POSTER_LABELS.resolve()
        if not poster_labels.is_relative_to((ROOT/'.cache').resolve()) or not poster_labels.is_file():
            parser.error('Private reviewed poster labels under .cache are required')
        fixtures['/poster-ground-truth.json'] = poster_labels
        poster_mount.extend(('--mount','type=bind,source='+str(poster_labels)+',target=/poster-ground-truth.json,readonly'))
    reviewed = None
    if args.appointments:
        labels_path = APPOINTMENT_LABELS.resolve()
        if not labels_path.is_relative_to((ROOT/'.cache').resolve()) or not labels_path.is_file():
            parser.error('Private reviewed appointment labels under .cache are required')
        reviewed = json.loads(labels_path.read_bytes())
        fixtures['/appointment-ground-truth.json'] = labels_path
        poster_mount.extend(('--mount','type=bind,source='+str(labels_path)+',target=/appointment-ground-truth.json,readonly'))
    docker=shutil.which('docker');marker=uuid4().hex;directory=ROOT/'.cache'/('candidate-runtime-'+marker);directory.mkdir()
    storage=directory/'storage';storage.mkdir();env_file=directory/'private.env';app_id=None;pg_id=None
    report={'passed':False,'stage':'initialize','production_writes':False,'source_code_sha256':source_digest()}
    def cli(argv,timeout=180):
        value=subprocess.run([docker,*argv],cwd=ROOT,capture_output=True,timeout=timeout,creationflags=FLAGS)
        if value.returncode:raise RuntimeError('Private candidate Docker command failed')
        return value.stdout.decode('utf-8').strip()
    def save(stage):report['stage']=stage;write_json(args.report,report)
    try:
        save('inspect-image')
        image=json.loads(cli(['image','inspect','--format','{{json .}}',args.image]));report['candidate_image_id']=image['Id']
        assert image['Config']['Env'] and 'OCR_RUNTIME_ENFORCE=1' in image['Config']['Env']
        db=cli(['compose','ps','-q','db']);db_image=cli(['inspect','--format','{{.Image}}',db])
        password=secrets.token_urlsafe(30);volume='ocr_candidate_'+marker
        env_file.write_text('POSTGRES_USER=ocr_test\nPOSTGRES_PASSWORD='+password+'\nPOSTGRES_DB=ocr_candidate_'+marker+'\n',encoding='utf-8')
        pg_id=cli(['run','-d','--pull','never','--network','none','--name','ocr-candidate-db-'+marker,'--label','ocr.private-candidate='+marker,'--env-file',str(env_file),'--mount','type=volume,source='+volume+',target=/var/lib/postgresql/data',db_image,'postgres','-p','15432','-c','listen_addresses=127.0.0.1'])
        pg=json.loads(cli(['container','inspect','--format','{{json .}}',pg_id]))
        assert pg['HostConfig']['NetworkMode']=='none' and not pg['HostConfig'].get('PortBindings') and len(pg['Mounts'])==1 and pg['Mounts'][0]['Name']==volume
        save('private-postgres-ready');deadline=time.monotonic()+60
        while True:
            ready=subprocess.run([docker,'exec',pg_id,'pg_isready','-h','127.0.0.1','-p','15432','-U','ocr_test'],capture_output=True,timeout=10,creationflags=FLAGS)
            if ready.returncode==0:break
            if time.monotonic()>deadline:raise RuntimeError('Private PostgreSQL readiness timeout')
            time.sleep(.3)
        env_file.write_text('DATABASE_URL=postgresql+psycopg://ocr_test:'+password+'@127.0.0.1:15432/ocr_candidate_'+marker+'\nSTORAGE_DIR=/test-storage\nOCR_PRIVATE_RUN_ID='+marker+'\nOCR_PRIVATE_PACKAGE_SHA='+package_digest(ROOT)+'\n',encoding='utf-8')
        font_mount=['--mount',r'type=bind,source=C:\Windows\Fonts\tahomabd.ttf,target=/grade-test-font.ttf,readonly']
        app_id=cli(['create','--name','ocr-candidate-app-'+marker,'--pull','never','--network','container:'+pg_id,'--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--pids-limit','128','--memory','512m','--tmpfs','/tmp:rw,nosuid,noexec,size=128m','--label','com.docker.compose.project=ocr-private-'+marker,'--label','com.docker.compose.service=candidate-test',*private_probe_label_arguments(image['Config'].get('Labels')),'--env-file',str(env_file),'--mount','type=bind,source='+str(storage)+',target=/test-storage','--mount',r'type=bind,source=C:\Windows\Fonts\arial.ttf,target=/test-font.ttf,readonly',*font_mount,*poster_mount,'--entrypoint','python',image['Id'],'-c',PROGRAM])
        report.update(private_app_container=app_id,private_database_container=pg_id)
        app=json.loads(cli(['container','inspect','--format','{{json .}}',app_id]));mounts=app['Mounts']
        assert app['HostConfig']['NetworkMode']=='container:'+pg_id and not app['HostConfig'].get('PortBindings') and app['HostConfig']['ReadonlyRootfs'] and len(mounts)==3+len(fixtures)
        assert any(m['Destination']=='/test-storage' and m['RW'] and same_docker_mount_source(m['Source'],storage) for m in mounts)
        assert any(m['Destination']=='/test-font.ttf' and not m['RW'] for m in mounts)
        assert any(m['Destination']=='/grade-test-font.ttf' and not m['RW'] and same_docker_mount_source(m['Source'],Path(r'C:\Windows\Fonts\tahomabd.ttf')) for m in mounts)
        for target,source in fixtures.items():
            assert any(m['Destination']==target and not m['RW'] and same_docker_mount_source(m['Source'],source) for m in mounts)
        save('private-api-acceptance');result=json.loads(cli(['start','--attach',app_id]))
        if not result['passed']:raise RuntimeError('Private Linux API acceptance failed: '+result.get('error_type','unknown')+' at probe line '+str(result.get('error_line','unknown')))
        if args.prominent_poster:
            assert result['real_prominent_poster_api_passed'] is True
            assert result['real_prominent_poster_sha256']==sha256(fixtures['/poster.jpg'].read_bytes()).hexdigest()
        if args.employee_regressions:
            assert result['real_blue_poster_api_passed'] and result['real_yellow_poster_api_passed']
        if args.appointments:
            assert result['real_appointment_samples_passed']
            assert result['appointment_ground_truth_sha256']==sha256(fixtures['/appointment-ground-truth.json'].read_bytes()).hexdigest()
            from app.excel import APPOINTMENT_HEADERS, WORKSPACE_SHEETS
            archive=base64.b64decode(result.pop('appointment_workbook_base64'))
            book=openpyxl.load_workbook(BytesIO(archive))
            assert book.sheetnames==list(WORKSPACE_SHEETS)
            sheet=book['Bổ nhiệm'];assert sheet.max_row==3 and sheet.max_column==8
            assert list(next(sheet.values))==APPOINTMENT_HEADERS
            for row, filename in enumerate(APPOINTMENT_FIXTURES, 2):
                source=reviewed['samples'][filename]['SOURCE_TEXT']
                assert sheet[f'B{row}'].value==source['ho_ten']
                assert sheet[f'E{row}'].value=='Cấp '+source['cap_bac']
                # NGÀY KÝ: the read signing date, else the effective date (export only).
                expected_signing=source['ngay_ky'] if result['appointment_signing_read'][filename] else source['ngay_hieu_luc']
                assert sheet[f'F{row}'].value==datetime.fromisoformat(expected_signing)
                assert sheet[f'G{row}'].value==datetime.fromisoformat(source['ngay_hieu_luc'])
                assert sheet[f'H{row}'].data_type=='s' and sheet[f'H{row}'].value==source['so_dien_thoai']
            book.close();result['appointment_workbook_passed']=True
        for key,expected_rows in [('workbook_base64',2),('revoked_workbook_base64',1)]:
            archive=base64.b64decode(result.pop(key));book=openpyxl.load_workbook(BytesIO(archive))
            assert book.sheetnames==['Bổ nhiệm','Điều chuyển','Nhân viên mới','Kiêm nhiệm']
            assert book['Bổ nhiệm'].max_column==8 and book['Bổ nhiệm'].max_row==1
            assert book['Điều chuyển'].max_column==9 and book['Nhân viên mới'].max_column==11
            assert book['Điều chuyển'].max_row==expected_rows and book['Nhân viên mới'].max_row==expected_rows
            # v0.5.4: an empty first sheet must not hide rows on a later tab.
            assert book.active.title==('Điều chuyển' if expected_rows==2 else 'Bổ nhiệm')
            if expected_rows==2:
                assert book['Điều chuyển']['H2'].value=='0901234567' and book['Điều chuyển']['H2'].data_type=='s'
                assert book['Nhân viên mới']['D2'].value==datetime(2026,11,20)
                assert book['Nhân viên mới']['E2'].value=='Cấp 3B'
            book.close()
        assert source_digest()==report['source_code_sha256']
        report.update(result,excel_three_sheets_passed=True,private_database_container=pg_id,private_app_container=app_id)
        save('completed')
    except Exception as error:
        report.update(passed=False,error_type=type(error).__name__)
        if isinstance(error,RuntimeError):report['error_stage']=str(error)
    finally:
        env_file.unlink(missing_ok=True)
        for key,container in [('private_app_stopped',app_id),('private_database_stopped',pg_id)]:
            if container:
                try:cli(['stop','--time','10',container]);report[key]=True
                except Exception:report[key]=False;report['passed']=False
        write_json(args.report,report)
    print(json.dumps(report,indent=2));return 0 if report['passed'] else 2


if __name__=='__main__':raise SystemExit(main())
