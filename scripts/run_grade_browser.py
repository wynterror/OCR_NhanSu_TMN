"""Real browser+Linux API+PG17, fresh private network and database.

Publish only the test app on a random localhost port. Never mount production
storage/Data, never connect to a production DB. An opt-in browser test uploads
local fixture files by using the test UI. Retain stopped private artifacts.
"""
from pathlib import Path
from uuid import uuid4
from io import BytesIO
from cleanup_private_networks import remove_private_network
import argparse, json, os, secrets, shutil, socket, subprocess, time, urllib.request
import openpyxl
from backup_deployment import ROOT, FLAGS, write_json
from verify_postgres17_backup import same_docker_mount_source
from verify_candidate_runtime import APPOINTMENT_LABELS
CONCURRENT_LABELS = ROOT / '.cache' / 'v060-kiemnhiem' / 'labels.private.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image',required=True)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--appointment-batch',action='store_true')
    args=parser.parse_args()
    if not args.report.resolve().is_relative_to((ROOT/'.cache').resolve()):parser.error('Private report required')
    if args.appointment_batch and (not APPOINTMENT_LABELS.resolve().is_relative_to((ROOT/'.cache').resolve()) or not APPOINTMENT_LABELS.is_file()):
        parser.error('Private reviewed appointment labels under .cache are required')
    marker=uuid4().hex;directory=ROOT/'.cache'/('grade-browser-'+marker);directory.mkdir()
    storage=directory/'storage';storage.mkdir();env_file=directory/'test.env'
    docker=shutil.which('docker');created=[];network=None;report={'passed':False,'production_writes':False,'directory':str(directory.relative_to(ROOT))}
    def cli(argv,timeout=60):
        result=subprocess.run([docker,*argv],cwd=ROOT,capture_output=True,timeout=timeout,creationflags=FLAGS)
        if result.returncode:raise RuntimeError('Private browser Docker command failed')
        return result.stdout.decode().strip()
    try:
        metadata=json.loads(cli(['image','inspect','--format','{{json .}}',args.image]));candidate=metadata['Id']
        # An internal Docker Desktop network cannot serve the host browser via
        # published ports. Use a dedicated bridge, app bound ONLY to localhost;
        # the DB has no published port and no production network attachment.
        network='ocr-grade-browser-'+marker;cli(['network','create','--driver','bridge',network])
        network_state=json.loads(cli(['network','inspect','--format','{{json .}}',network]))
        assert network_state['Driver']=='bridge' and network_state['Name']==network
        db_image=cli(['inspect','--format','{{.Image}}',cli(['compose','ps','-q','db'])])
        database='ocr_grade_'+marker;password=secrets.token_urlsafe(30);db_name=network+'-db'
        env_file.write_text('POSTGRES_USER=ocr_test\nPOSTGRES_PASSWORD='+password+'\nPOSTGRES_DB='+database+'\n',encoding='utf-8')
        db=cli(['run','-d','--pull','never','--name',db_name,'--network',network,'--label','ocr.private-grade-browser='+marker,'--env-file',str(env_file),'--mount','type=volume,source=ocr_grade_'+marker+',target=/var/lib/postgresql/data',db_image]);created.append(db)
        db_state=json.loads(cli(['inspect','--format','{{json .}}',db]));assert not db_state['HostConfig'].get('PortBindings')
        deadline=time.monotonic()+45
        while subprocess.run([docker,'exec',db,'pg_isready','-U','ocr_test'],capture_output=True,creationflags=FLAGS).returncode:
            if time.monotonic()>deadline:raise RuntimeError('Private DB readiness timeout')
            time.sleep(.3)
        with socket.socket() as probe:probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
        assert port>20000 and port not in (5432,5433,8000,8001)
        env_file.write_text('DATABASE_URL=postgresql+psycopg://ocr_test:'+password+'@'+db_name+':5432/'+database+'\nSTORAGE_DIR=/test-storage\n',encoding='utf-8')
        app=cli(['create','--name',network+'-app','--pull','never','--network',network,'--publish','127.0.0.1:'+str(port)+':8000','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--pids-limit','128','--memory','768m','--tmpfs','/tmp:rw,nosuid,noexec,size=128m','--label','ocr.private-grade-browser='+marker,'--env-file',str(env_file),'--mount','type=bind,source='+str(storage)+',target=/test-storage',candidate]);created.append(app)
        state=json.loads(cli(['inspect','--format','{{json .}}',app]))
        assert state['Image']==candidate and state['HostConfig']['NetworkMode']==network and state['HostConfig']['ReadonlyRootfs']
        assert len(state['Mounts'])==1 and state['Mounts'][0]['Destination']=='/test-storage' and same_docker_mount_source(state['Mounts'][0]['Source'],storage)
        ports=state['HostConfig']['PortBindings'];assert list(ports)==['8000/tcp'] and ports['8000/tcp']==[{'HostIp':'127.0.0.1','HostPort':str(port)}]
        cli(['start',app]);env_file.unlink();base='http://127.0.0.1:'+str(port)
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}));deadline=time.monotonic()+40
        while True:
            try:
                health=json.load(opener.open(base+'/api/health',timeout=3));assert health['version']=='0.6.10';break
            except Exception:
                if time.monotonic()>deadline:raise RuntimeError('Private app readiness timeout')
                time.sleep(.3)
        proof="from app.db import engine; from sqlalchemy import text; from sqlalchemy.engine import make_url; import os; u=make_url(os.environ['DATABASE_URL']); assert u.host=="+repr(db_name)+" and u.database=="+repr(database)+"; c=engine.connect(); assert c.execute(text('SELECT current_database(), inet_server_port()')).one()==("+repr(database)+",5432); assert c.scalar(text('SELECT count(*) FROM documents'))==0; assert c.scalar(text('SHOW server_version')).startswith('17.'); c.close(); print('Private PG17 empty database verified')"
        assert cli(['exec',app,'python','-c',proof])=='Private PG17 empty database verified'
        report['private_database_verified']=True
        from PIL import Image,ImageDraw,ImageFont
        image=Image.new('RGB',(1900,1100),'#087daf');draw=ImageDraw.Draw(image);font=ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf',40)
        draw.rounded_rectangle((60,500,1800,850),radius=20,outline='yellow',width=5)
        for x,y,value in [(70,70,'CHÀO MỪNG NHÂN SỰ MỚI'),(70,230,'Ngày gia nhập: 27/11/2026'),(100,580,'ANH: Nhân Sự Giả Lập'),(100,710,'Chức vụ: Chỉ huy trưởng')]:draw.text((x,y),value,font=font,fill='white')
        image.save(directory/'synthetic.png')
        for number in range(1, 6):
            # Encode distinct pixels because the OS/browser clipboard can re-encode PNGs.
            copy=image.copy()
            ImageDraw.Draw(copy).text((1550, 970), str(number), font=font, fill='white')
            copy.save(directory/f'clipboard-{number}.png')
            copy.close()
        image.close()
        child_env={**os.environ,'OCR_GRADE_TEST_URL':base,'OCR_GRADE_TEST_RUN':marker,
                   'OCR_APPOINTMENT_BATCH_TEST':'1' if args.appointment_batch else '0',
                   'OCR_APPOINTMENT_LABELS':str(APPOINTMENT_LABELS),'OCR_CONCURRENT_LABELS':str(CONCURRENT_LABELS)}
        with (directory/'browser.log').open('wb') as log:
            process=subprocess.Popen(['node','scripts/verify_grade_browser.cjs'],cwd=ROOT,env=child_env,
                                     stdout=log,stderr=subprocess.STDOUT,creationflags=FLAGS)
            restarted=False
            try:
                deadline=time.monotonic()+330
                while process.poll() is None:
                    if time.monotonic()>deadline:
                        raise RuntimeError('Private browser acceptance timeout')
                    signal_file=directory/'restart.request'
                    if args.appointment_batch and not restarted and signal_file.is_file():
                        assert signal_file.read_text(encoding='ascii')==marker
                        runtime=json.loads(cli(['inspect','--format','{{json .}}',app]))
                        assert runtime['Image']==candidate and runtime['Config']['Labels']['ocr.private-grade-browser']==marker
                        assert runtime['HostConfig']['NetworkMode']==network
                        cli(['restart','--time','3',app])
                        restart_deadline=time.monotonic()+30
                        while True:
                            try:
                                health=json.load(opener.open(base+'/api/health',timeout=2))
                                assert health['version']=='0.6.10' and health['database']=='postgresql:ok'
                                break
                            except Exception:
                                if time.monotonic()>restart_deadline:
                                    raise RuntimeError('Private restarted app did not become ready') from None
                                time.sleep(.3)
                        (directory/'restart.ready').write_text(marker,encoding='ascii')
                        restarted=True
                    time.sleep(.1)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=10)
        if process.returncode:raise RuntimeError('Private browser acceptance failed; inspect private browser.log')
        browser=json.loads((directory/'browser.json').read_text());assert browser['passed']
        expected_documents=47 if args.appointment_batch else 0
        assert sum(path.is_file() for path in storage.rglob('*'))==expected_documents
        deleted="from app.db import engine; from sqlalchemy import text; c=engine.connect(); assert c.scalar(text('SELECT count(*) FROM documents'))=="+str(expected_documents)+"; assert c.execute(text('SELECT actor_id,cleanup_status FROM document_permanent_deletions')).all()==[('ANONYMOUS_LAN', 'DELETED')]*2; c.close()"
        cli(['exec',app,'python','-c',deleted])
        for name,rows in [('confirmed.xlsx',2),('revoked.xlsx',1)]:
            book=openpyxl.load_workbook(directory/name);assert book.sheetnames==['Bổ nhiệm','Điều chuyển','Nhân viên mới','Kiêm nhiệm']
            assert book['Điều chuyển'].max_column==9 and book['Nhân viên mới'].max_column==11 and book['Nhân viên mới'].max_row==rows
            if rows==2:assert book['Nhân viên mới']['E2'].value=='Cấp 2D'
            book.close()
        if args.appointment_batch:
            assert browser['real_mixed_batch_passed'] and browser['batch_resilience']['passed'] and browser['batch_picker']['passed'] and restarted
            report['private_app_restart_passed']=True
            report['app_container_cgroup_peak_mib']=round(int(cli(['exec',app,'cat','/sys/fs/cgroup/memory.peak']))/1048576,2)
            book=openpyxl.load_workbook(directory/'appointment-batch.xlsx')
            assert [book[name].max_column for name in book.sheetnames]==[8,9,11,9]
            sheet=book['Bổ nhiệm'];assert sheet.max_row==3 and {sheet['E2'].value,sheet['E3'].value}=={'Cấp 3B','Cấp 4A'}
            assert all(sheet[f'F{r}'].data_type==sheet[f'G{r}'].data_type=='d' and sheet[f'H{r}'].data_type=='s' for r in (2,3))
            assert set(browser['signing_review'])=={'bo_nhiem_1.jpg','bo_nhiem_2.jpg'} and all(v['located'] and v['saved_matches_label'] for v in browser['signing_review'].values())
            # NGÀY KÝ falls back to the effective date when the signing date was not read.
            unread=[v for v in browser['signing_review'].values() if not v.get('signing_read')]
            assert sum(sheet[f'F{r}'].value==sheet[f'G{r}'].value for r in (2,3))>=len(unread)
            report['signing_unread_exported_with_effective_date']=len(unread)
            report['signing_review_passed']=True
            # Kiêm nhiệm row saved by the reviewer, exported on the 4th sheet.
            concurrent=json.loads(CONCURRENT_LABELS.read_text(encoding='utf-8'))['samples']['Kiem_nhiem_1.jpg']
            kiem=book['Kiêm nhiệm'];assert kiem.max_row==2 and kiem.max_column==9
            from datetime import datetime
            assert [c.value for c in kiem[2]][1:]==[concurrent['ho_ten'],concurrent['chuc_vu_hien_tai'],concurrent['cong_trinh_hien_tai'],
                concurrent['chuc_vu_kiem_nhiem'],concurrent['cong_trinh_kiem_nhiem'],datetime.fromisoformat(concurrent['ngay_hieu_luc']),concurrent['so_dien_thoai'],concurrent['email']]
            assert kiem['G2'].data_type=='d' and kiem['H2'].data_type=='s'
            report['concurrent_review_export_passed']=True
            # Signing-line location for new and legacy records on this private DB only.
            snapshot=("import json\nfrom sqlalchemy import select\nfrom app.db import SessionLocal, Document\nstrip={strip}\n"
                "with SessionLocal() as s:\n rows=s.scalars(select(Document).where(Document.document_type=='APPOINTMENT_DECISION',Document.filename.in_(('bo_nhiem_1.jpg','bo_nhiem_2.jpg')))).all()\n out={{}}\n"
                " for d in rows:\n  j=dict(d.ocr_json or {{}})\n  out[str(d.id)]={{'has_key':'signing_region' in j,'bbox':(j.get('signing_region') or {{}}).get('bbox'),'ngay_ky':str(d.ngay_ky),'ngay_hieu_luc':str(d.ngay_hieu_luc),'status':d.status}}\n"
                "  if strip:\n   j.pop('signing_region',None);d.ocr_json=j\n if strip:s.commit()\nprint(json.dumps(out))")
            region=lambda doc:json.load(opener.open(base+'/api/documents/'+doc+'/signing-region',timeout=120))
            new=json.loads(cli(['exec',app,'python','-c',snapshot.format(strip=False)]))
            assert len(new)==2 and all(v['has_key'] and v['bbox'] for v in new.values()),'labelled appointments lack stored signing regions'
            assert all(region(doc)=={'region':region(doc)['region'],'source':'stored'} and region(doc)['region']['bbox']==v['bbox'] for doc,v in new.items()),'stored signing region not served'
            before=json.loads(cli(['exec',app,'python','-c',snapshot.format(strip=True)]))
            legacy={doc:region(doc) for doc in before}
            assert all(value['source']=='located' and value['region'] and value['region']['bbox']==new[doc]['bbox'] for doc,value in legacy.items()),'legacy signing region not re-located'
            assert all(region(doc)['source']=='located' for doc in before),'legacy region not cached'
            after=json.loads(cli(['exec',app,'python','-c',snapshot.format(strip=False)]))
            assert all(not v['has_key'] for v in after.values()),'legacy lookup wrote to the database'
            assert {d:{k:v[k] for k in ('ngay_ky','ngay_hieu_luc','status')} for d,v in after.items()}=={d:{k:v[k] for k in ('ngay_ky','ngay_hieu_luc','status')} for d,v in new.items()},'legacy lookup changed record fields'
            report['signing_stored_and_legacy_passed']=True
            report['signing_bboxes']={number:v['bbox'] for number,v in enumerate(new.values(),1)}
            book.close()
        report.update(passed=True,private_browser=browser,candidate_image_id=candidate,excel_verified=True,
                      private_image_cleanup_verified=True)
    except Exception as exc:
        report.update(error_type=type(exc).__name__)
        if isinstance(exc,AssertionError) and str(exc):report['assertion']=str(exc)
        if isinstance(exc,RuntimeError):report['error_stage']=str(exc)
    finally:
        env_file.unlink(missing_ok=True)
        for container in reversed(created):
            try:cli(['stop','--time','8',container])
            except Exception:report.update(passed=False,stop_failed=True)
        report['private_containers_stopped']=not report.get('stop_failed',False)
        if network:
            report['private_network_removed']=remove_private_network(cli,network)
        write_json(args.report,report)
    print(json.dumps(report,indent=2));return 0 if report['passed'] else 2


if __name__=='__main__':raise SystemExit(main())
