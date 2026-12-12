"""Controlled OCR-only probes; no API/DB calls or personnel writes.

Full posters + original transfer image. Reports contain aggregate fixture IDs;
field/candidate data stays under .cache. Optional source/models are readonly
mounts in a private no-network container, never part of the production image.
"""
from pathlib import Path
from uuid import uuid4
import argparse,json,os,shutil,subprocess,sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'scripts'))
from verify_postgres17_backup import private_probe_label_arguments,same_docker_mount_source
from benchmark_employee_roi import compare

PROGRAM=r'''import sys,os,json,re,hashlib,subprocess,platform,importlib.util
from pathlib import Path
if os.getenv('PROBE_SOURCE')=='1':sys.path.insert(0,'/candidate')
from PIL import Image,__version__ as pillow_version
import pytesseract
from app.ocr import configure_tesseract,ocr_image_details
from app.document_processing import process_ocr_result
from app.parser import extract_article_1
from app.employee_grade import classify_employee_grade, ocr_title_evidence
configure_tesseract()
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def models(path):
 return {name:{'sha256':digest(Path(path)/(name+'.traineddata')),'bytes':(Path(path)/(name+'.traineddata')).stat().st_size} for name in ('vie','eng')}
listing=subprocess.run([pytesseract.pytesseract.tesseract_cmd,'--list-langs'],capture_output=True,text=True,timeout=10)
match=re.search(r'in "([^"]+)"',listing.stdout+listing.stderr)
if not match:raise RuntimeError('Effective tessdata path could not be identified')
general_dir=Path(match[1])
import app.employee_roi_ocr as employee_module
if os.getenv('PROBE_BASELINE_MODULE'):
 spec=importlib.util.spec_from_file_location('probe_old_employee',os.environ['PROBE_BASELINE_MODULE'])
 old=importlib.util.module_from_spec(spec);sys.modules[spec.name]=old;spec.loader.exec_module(old)
 employee_module.extract_employee_image=old.extract_employee_image;employee_module.VERSION=old.VERSION
packaged=Path(employee_module.__file__).resolve().parents[1]/'ocr_models/employee'
employee_dir=Path(os.getenv('EMPLOYEE_TESSDATA_DIR',str(packaged if packaged.is_dir() else general_dir)))
version=subprocess.run([pytesseract.pytesseract.tesseract_cmd,'--version'],capture_output=True,text=True,timeout=10)
versions=(version.stdout+version.stderr).splitlines()
runtime={'tesseract':versions[0].strip(),'leptonica':next((s.strip() for s in versions if 'leptonica-' in s),None),'python':platform.python_version(),'pillow':pillow_version,'pytesseract':pytesseract.__version__,'TESSDATA_PREFIX_set':bool(os.getenv('TESSDATA_PREFIX')),'general_models':models(general_dir),'employee_models':models(employee_dir),'opencv_installed':importlib.util.find_spec('cv2') is not None}
original=pytesseract.image_to_data;calls=[]
def instrument(image,*args,**kwargs):
 config=kwargs.get('config','')
 if os.getenv('EMPLOYEE_TESSDATA_DIR') and re.search(r'--psm (?:6|7)(?:\s|$)',config) and '--tessdata-dir' not in config:
  kwargs['config']=config+' --tessdata-dir "'+str(employee_dir)+'"'
 safe_config=re.sub(r'--tessdata-dir\s+(?:"[^"]+"|\S+)','--tessdata-dir <explicit-models>',kwargs.get('config',''))
 calls.append({'pixels_sha256':hashlib.sha256(image.tobytes()).hexdigest(),'size':image.size,'mode':image.mode,'language':kwargs.get('lang'),'config':safe_config})
 return original(image,*args,**kwargs)
pytesseract.image_to_data=instrument
out={}
for name in json.loads(os.environ['PROBE_SAMPLE_NAMES']):
 calls.clear()
 path=Path(os.getenv('PROBE_FIXTURES','/fixtures'))/name
 with Image.open(path) as image:
  general=ocr_image_details(image)
  processed=process_ocr_result(general,image=image,image_height=image.height*general.scale)
  old=extract_article_1(general.text,ocr_words=general.words) if name=='anh.jpg' else None
 grade=classify_employee_grade(processed.fields.get('chuc_vu'),ocr_title_evidence(processed.ocr_json)) if name!='anh.jpg' else None
 out[name]={'fields':processed.fields,'status':processed.status,'document_type':processed.classification.document_type,'metrics':processed.metrics,'evidence':processed.ocr_json.get('employee_information'),'grade':grade,'general_text':general.text,'general_words':general.words,'general_scale':general.scale,'ocr_calls':list(calls),'image_sha256':digest(path),'transfer_unchanged':old.fields==processed.fields if old else None}
peak=None
try:peak=int(Path('/sys/fs/cgroup/memory.peak').read_text())
except (OSError,ValueError):pass
print(json.dumps({'runtime':runtime,'images':out,'cgroup_memory_peak_bytes':peak},ensure_ascii=True))
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--docker',action='store_true')
    parser.add_argument('--source-workspace',action='store_true')
    parser.add_argument('--employee-model-directory',type=Path)
    parser.add_argument('--ground-truth',type=Path,required=True)
    parser.add_argument('--label',default='probe')
    parser.add_argument('--image')
    parser.add_argument('--baseline-module',type=Path)
    args=parser.parse_args()
    if not args.ground_truth.resolve().is_relative_to((ROOT/'.cache').resolve()):parser.error('Ground truth must remain private under .cache')
    labels=json.loads(args.ground_truth.read_text(encoding='utf-8-sig'))
    if not isinstance(labels,dict) or not labels or any(
        not isinstance(name,str) or Path(name).name!=name or name=='anh.jpg'
        or not (ROOT/'Data'/name).is_file() for name in labels):
        parser.error('Ground truth must reference existing full poster files in Data')
    sample_names=json.dumps(['anh.jpg',*labels],ensure_ascii=True,separators=(',',':'))
    if args.employee_model_directory:
        for lang in ('vie','eng'):
            if not (args.employee_model_directory/(lang+'.traineddata')).is_file():parser.error('Both traineddata files required')
    directory=ROOT/'.cache'/('ocr-environment-'+uuid4().hex);directory.mkdir()
    container=None;docker=shutil.which('docker');report={'passed':False,'production_writes':False,'label':args.label}
    def cli(argv):
        value=subprocess.run([docker,*argv],cwd=ROOT,capture_output=True,timeout=140,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        if value.returncode:raise RuntimeError('Private OCR probe Docker command failed')
        return value.stdout.decode('utf-8').strip()
    try:
        if args.docker:
            if not docker:raise RuntimeError('Docker not available')
            if args.image:image_id=cli(['image','inspect','--format','{{.Id}}',args.image])
            else:
                app=cli(['compose','ps','-q','app']);image_id=cli(['inspect','--format','{{.Image}}',app])
            metadata=json.loads(cli(['image','inspect','--format','{{json .}}',image_id]))
            name='ocr-environment-'+uuid4().hex
            mounts={str(ROOT/'Data'):'/fixtures'}
            argv=['--env','PROBE_SAMPLE_NAMES='+sample_names]
            if args.source_workspace:
                mounts[str(ROOT/'app')]='/candidate/app';argv+=['--env','PROBE_SOURCE=1']
                if (ROOT/'ocr_models').is_dir():mounts[str(ROOT/'ocr_models')]='/candidate/ocr_models'
            if args.employee_model_directory:mounts[str(args.employee_model_directory.resolve())]='/models';argv+=['--env','EMPLOYEE_TESSDATA_DIR=/models']
            for source,dest in mounts.items():argv+=['--mount',f'type=bind,source={source},target={dest},readonly']
            container=cli(['create','--name',name,'--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--pids-limit','128','--memory','512m','--tmpfs','/tmp:rw,nosuid,noexec,size=128m','--label','com.docker.compose.project='+name,'--label','com.docker.compose.service=environment-probe',*private_probe_label_arguments(metadata['Config'].get('Labels')),*argv,'--entrypoint','python',image_id,'-c',PROGRAM])
            value=json.loads(cli(['container','inspect','--format','{{json .}}',container]))
            safe=value['HostConfig']['NetworkMode']=='none' and not value['HostConfig'].get('PortBindings') and value['HostConfig']['ReadonlyRootfs'] and len(value['Mounts'])==len(mounts)
            safe=safe and all(not m['RW'] and any(m['Destination']==dest and same_docker_mount_source(m['Source'],source) for source,dest in mounts.items()) for m in value['Mounts'])
            if not safe:raise RuntimeError('Unsafe OCR probe; not started')
            result=json.loads(cli(['start','--attach',container]))
            state=json.loads(cli(['container','inspect','--format','{{json .State}}',container]))
            if state['Running'] or state['ExitCode']!=0:raise RuntimeError('Private OCR probe did not finish')
            report['image_id']=image_id
        else:
            env={**os.environ,'PROBE_FIXTURES':str(ROOT/'Data'),'PROBE_SAMPLE_NAMES':sample_names,'PYTHONUTF8':'1'}
            if args.baseline_module:
                if not args.baseline_module.resolve().is_relative_to((ROOT/'.cache').resolve()):raise RuntimeError('Baseline must remain private under .cache')
                env['PROBE_BASELINE_MODULE']=str(args.baseline_module.resolve())
            if args.employee_model_directory:env['EMPLOYEE_TESSDATA_DIR']=str(args.employee_model_directory.resolve())
            from threading import Thread,Event
            from benchmark_workspace import process_rss
            stop=Event();samples=[]
            def sample():
                while not stop.wait(.05):
                    try:samples.append(process_rss())
                    except Exception:pass
            thread=Thread(target=sample,daemon=True);thread.start()
            try:result=subprocess.run([sys.executable,'-c',PROGRAM],cwd=ROOT,env=env,capture_output=True,timeout=140)
            finally:stop.set();thread.join(2)
            report['host_sampled_python_children_rss_bytes']=max((v for v in samples if v),default=None)
            if result.returncode:raise RuntimeError('Host OCR probe failed')
            result=json.loads(result.stdout)
        (directory/'fields.private.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        rows=[]
        for number,(name,truth) in enumerate(labels.items(),1):
            item=result['images'][name]
            region=(item['evidence'] or {}).get('region')
            rows.append({'fixture':number,**compare(item['fields'],truth),
                         'document_type':item['document_type'],'image_sha256':item['image_sha256'],
                         'grade_status':item['grade']['grade_status'],'cap_bac':item['grade']['cap_bac'],
                         'review':item['status']=='REVIEW','seconds':item['metrics']['total_processing_ms']/1000,
                         'region':region,'ocr_calls':item['ocr_calls']})
        report.update(runtime=result['runtime'],rows=rows,transfer_unchanged=result['images']['anh.jpg']['transfer_unchanged'],cgroup_memory_peak_bytes=result['cgroup_memory_peak_bytes'],calibration_only=True,passed=True)
    except Exception as error:
        report['error_type']=type(error).__name__
        if isinstance(error,RuntimeError):report['error_stage']=str(error)
    finally:
        if container:
            state=json.loads(cli(['container','inspect','--format','{{json .State}}',container]))
            if state['Running']:cli(['stop','--time','5',container])
            report['private_probe_stopped']=True
    (directory/'summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print('OCR environment report:',directory.relative_to(ROOT));print(json.dumps(report,indent=2))
    return 0 if report['passed'] else 2


if __name__=='__main__':raise SystemExit(main())
