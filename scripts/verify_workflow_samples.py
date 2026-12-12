"""Read-only real-image classification/field assessment on Windows or Docker.

Raw OCR/personnel stay private in .cache. Docker mode uses an isolated, bounded
container with only a readonly Data mount, no network/database/app startup.
No production record is uploaded, patched, restored or revoked.
"""
from pathlib import Path
from uuid import uuid4
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verify_postgres17_backup import private_probe_label_arguments,same_docker_mount_source

SAMPLES={'anh.jpg':'TRANSFER_DECISION',**{name:'NEW_EMPLOYEE' for name in ('chao_mung.png','chao_mung_2.png','chao_mung_3.png','chao_mung_4.png')}}
PROGRAM='''import json,inspect
from PIL import Image
from app.ocr import ocr_image_details
from app.document_processing import process_ocr_result
from app.parser import extract_article_1
out={}
for name in ('anh.jpg','chao_mung.png','chao_mung_2.png','chao_mung_3.png','chao_mung_4.png'):
    with Image.open('/fixtures/'+name) as image:
        result=ocr_image_details(image)
        options={'image':image} if 'image' in inspect.signature(process_ocr_result).parameters else {}
        processed=process_ocr_result(result,image_height=image.height*result.scale,**options)
    old=extract_article_1(result.text,ocr_words=result.words) if name=='anh.jpg' else None
    out[name]={'document_type':processed.classification.document_type,'classification_status':processed.classification.classification_status,'status':processed.status,'fields':processed.fields,'classification':processed.classification.to_dict(),'warnings':processed.warnings,'timings':processed.metrics,'employee_information':processed.ocr_json.get('employee_information'),'transfer_unchanged':old.fields==processed.fields if old else None}
print(json.dumps(out,ensure_ascii=True))
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--docker',action='store_true')
    parser.add_argument('--label',default='assessment')
    parser.add_argument('--require-employee-roi',action='store_true')
    args=parser.parse_args()
    for name in SAMPLES:
        if not (ROOT/'Data'/name).is_file():parser.error('Real sample missing: '+name)
    directory=ROOT/'.cache'/('workflow-samples-'+args.label+'-'+uuid4().hex)
    directory.mkdir(parents=True)
    report={'passed':False,'production_writes':False,'runtime':'docker' if args.docker else 'host','private_directory':str(directory.relative_to(ROOT))}
    container=None;docker=shutil.which('docker')
    def cli(arguments):
        result=subprocess.run([docker,*arguments],cwd=ROOT,capture_output=True,timeout=110,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        if result.returncode:raise RuntimeError('Docker sample command failed')
        return result.stdout.decode('utf-8').strip()
    try:
        if args.docker:
            if not docker:raise RuntimeError('Docker CLI unavailable')
            app=cli(['compose','ps','-q','app']);image_id=cli(['inspect','--format','{{.Image}}',app])
            image=json.loads(cli(['image','inspect','--format','{{json .}}',image_id]))
            name='ocr-sample-probe-'+uuid4().hex
            container=cli(['create','--name',name,'--network','none','--read-only','--cap-drop','ALL',
                '--security-opt','no-new-privileges','--pids-limit','128','--memory','512m',
                '--tmpfs','/tmp:rw,nosuid,noexec,size=128m',
                '--label','com.docker.compose.project='+name,'--label','com.docker.compose.service=sample-probe',
                *private_probe_label_arguments(image['Config'].get('Labels')),
                '--mount','type=bind,source='+str(ROOT/'Data')+',target=/fixtures,readonly',
                '--entrypoint','python',image_id,'-c',PROGRAM])
            value=json.loads(cli(['container','inspect','--format','{{json .}}',container]))
            mounts=value['Mounts']
            if (value['HostConfig']['NetworkMode']!='none' or value['HostConfig'].get('PortBindings') or not value['HostConfig']['ReadonlyRootfs'] or len(mounts)!=1 or mounts[0]['Destination']!='/fixtures' or mounts[0]['RW'] or not same_docker_mount_source(mounts[0]['Source'],ROOT/'Data')):
                raise RuntimeError('Unsafe sample probe configuration; not started')
            result=json.loads(cli(['start','--attach',container]))
            state=json.loads(cli(['container','inspect','--format','{{json .State}}',container]))
            if state['Running'] or state['ExitCode']!=0:raise RuntimeError('Sample probe did not finish')
            report.update(image_id=image_id,isolated_probe_finished=True)
        else:
            program=PROGRAM.replace("'/fixtures/'","str(ROOT/'Data')+'/'")
            namespace={'ROOT':ROOT};exec(program.replace('print(json.dumps(out,ensure_ascii=True))',''),namespace)
            result=namespace['out']
        (directory/'ocr-results.private.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        report['samples']={name:{'document_type':value['document_type'],'classification_status':value['classification_status'],'extraction_status':value['status'],'sha256':hashlib.sha256((ROOT/'Data'/name).read_bytes()).hexdigest(),'transfer_unchanged':value['transfer_unchanged'],'timings':value['timings'],'region':(value.get('employee_information') or {}).get('region'),'field_review':(value.get('employee_information') or {}).get('field_review'),'missing_fields':sum(not v for v in value['fields'].values())} for name,value in result.items()}
        report['passed']=all(result[name]['document_type']==kind for name,kind in SAMPLES.items()) and result['anh.jpg']['transfer_unchanged']
        if args.require_employee_roi:
            roi_ok=all((result[name].get('employee_information') or {}).get('version') in ('employee-spatial-v2','employee-spatial-v3','employee-spatial-v4') and ((result[name].get('employee_information') or {}).get('region') or {}).get('is_verified') and all(result[name]['fields'][k] for k in ('ho_ten','chuc_vu','ngay_gia_nhap')) for name,kind in SAMPLES.items() if kind=='NEW_EMPLOYEE')
            report['employee_roi_runtime_passed']=bool(roi_ok)
            report['passed']=report['passed'] and bool(roi_ok)
    except Exception as error:
        report['error_type']=type(error).__name__
        if isinstance(error,RuntimeError):report['error_stage']=str(error)
    finally:
        if container:
            try:
                state=json.loads(cli(['container','inspect','--format','{{json .State}}',container]))
                if state['Running']:cli(['stop','--time','5',container])
                report['private_probe_stopped']=True
            except Exception:report['private_probe_stop_failed']=True;report['passed']=False
    (directory/'summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2));return 0 if report['passed'] else 2


if __name__=='__main__':raise SystemExit(main())
