"""Matched baseline/new OCR benchmark. Requires local reviewed ground truth.

Public summary uses fixture IDs; necessary field candidates stay private.
No debug crops are saved. Original images/production DB are never modified.
"""
from pathlib import Path
from uuid import uuid4
from time import perf_counter
from threading import Thread,Event
from statistics import mean
import argparse,json,sys,unicodedata,hashlib

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from PIL import Image
from app.ocr import ocr_image_details
from app.employee_roi_ocr import extract_employee_image
from app.document_classifier import fold
from benchmark_workspace import process_rss
from app.new_employee_extractor import accent_fold


def edit_distance(actual,expected):
    previous=list(range(len(expected)+1))
    for i,a in enumerate(actual,1):
        current=[i]
        for j,b in enumerate(expected,1):
            current.append(min(previous[j]+1,current[-1]+1,previous[j-1]+(a!=b)))
        previous=current
    return previous[-1]


def diacritic_substitutions(actual,expected):
    # Align casefolded NFC characters; only count substitutions with identical
    # unaccented bases. Missing fields/deletions are reported separately by CER.
    grid=[[(0,0)]*(len(expected)+1) for _ in range(len(actual)+1)]
    for i in range(len(actual)+1):grid[i][0]=(i,0)
    for j in range(len(expected)+1):grid[0][j]=(j,0)
    for i,a in enumerate(actual,1):
        for j,b in enumerate(expected,1):
            sub=grid[i-1][j-1]
            options=[(sub[0]+(a!=b),sub[1]+int(a!=b and accent_fold(a)==accent_fold(b))),
                (grid[i-1][j][0]+1,grid[i-1][j][1]),(grid[i][j-1][0]+1,grid[i][j-1][1])]
            grid[i][j]=min(options,key=lambda x:x[0])
    return grid[-1][-1][1]


def compare(actual,truth):
    keys=('ho_ten','chuc_vu','ngay_gia_nhap')
    recognized='\n'.join(unicodedata.normalize('NFC',actual.get(k) or '').casefold() for k in keys[:2])
    expected='\n'.join(unicodedata.normalize('NFC',truth[k]).casefold() for k in keys[:2])
    return {'exact':{k:actual.get(k)==truth[k] for k in keys},'missing':sum(not actual.get(k) for k in keys),
        'outside_leak':bool(actual.get('chuc_vu') and fold(actual['chuc_vu']).startswith(fold(truth['chuc_vu'])) and len(fold(actual['chuc_vu']))>len(fold(truth['chuc_vu']))),
        'diacritic_substitutions':diacritic_substitutions(recognized,expected),
        'character_edits':edit_distance(recognized,expected),'reference_characters':len(expected),
        'word_edits':edit_distance(recognized.split(),expected.split()),'reference_words':len(expected.split())}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--ground-truth',type=Path,required=True);parser.add_argument('--baseline-module',type=Path,required=True)
    args=parser.parse_args()
    import importlib.util
    spec=importlib.util.spec_from_file_location('baseline_employee',args.baseline_module);module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    labels=json.loads(args.ground_truth.read_text(encoding='utf-8-sig'));out=ROOT/'.cache'/('employee-roi-benchmark-'+uuid4().hex);out.mkdir(parents=True)
    rows=[];private=[];stop=Event();samples=[]
    def sampler():
        while not stop.is_set():
            try:samples.append(process_rss())
            except Exception:pass
            stop.wait(.05)
    thread=Thread(target=sampler,daemon=True);thread.start()
    try:
        for number,(name,truth) in enumerate(labels.items(),1):
            path=ROOT/'Data'/name
            if not path.is_file():rows.append({'fixture':number,'status':'NOT_TESTED'});continue
            with Image.open(path) as image:
                start=perf_counter();general=ocr_image_details(image);old=module.extract_new_employee(general.text,ocr_words=general.words);baseline_s=perf_counter()-start
                start=perf_counter();new,evidence=extract_employee_image(image,general);new_s=general.seconds+perf_counter()-start
            rows.append({'fixture':number,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'baseline':{**compare(old.fields,truth),'review':old.status=='REVIEW','seconds':round(baseline_s,3)},'new':{**compare(new.fields,truth),'review':new.status=='REVIEW','seconds':round(new_s,3),'passes':1+evidence['roi_ocr_passes'],'region':evidence['region']}})
            private.append({'fixture':number,'expected':truth,'baseline':old.fields,'new':new.fields,'evidence':evidence})
    finally:stop.set();thread.join(2)
    totals={}
    tested=[r for r in rows if 'new' in r]
    if not tested:raise RuntimeError('No real images were tested; no accuracy report')
    for stage in ('baseline','new'):
        totals[stage]={'n':len(tested),'field_exact':{k:sum(r[stage]['exact'][k] for r in tested)/len(tested) for k in ('ho_ten','chuc_vu','ngay_gia_nhap')},'missing_rate':sum(r[stage]['missing'] for r in tested)/(3*len(tested)),'outside_leak_rate':mean(r[stage]['outside_leak'] for r in tested),'review_rate':mean(r[stage]['review'] for r in tested),'mean_seconds':mean(r[stage]['seconds'] for r in tested),'p95_seconds':None,'diacritic_substitutions':sum(r[stage]['diacritic_substitutions'] for r in tested),
            'cer':sum(r[stage]['character_edits'] for r in tested)/sum(r[stage]['reference_characters'] for r in tested),
            'wer':sum(r[stage]['word_edits'] for r in tested)/sum(r[stage]['reference_words'] for r in tested)}
    import pytesseract
    summary={'rows':rows,'totals':totals,'false_positive_rate':None,'false_positive_reason':'No labelled negative corpus; synthetic negatives are tests, not accuracy estimates','p95_reason':'Only four calibration posters; insufficient for stable p95','sampled_peak_python_children_rss_mib':round(max(x for x in samples if x)/1048576,2) if any(samples) else None,'ram_sampling_ms':50,'ground_truth_note':'Case1 original says Thành unlike Thanh in prompt; case4 prompt spelling remains an unconfirmed personnel identity. No automatic name correction.','calibration_only':True,
        'metric_definition':'Exact match NFC with accents; CER/WER for name+job casefolded NFC, Unicode code points/whitespace syllables. Diacritic substitutions exclude deletions/missing fields; read together with CER/missing. Leakage checked against labelled job prefix/extra text.','tesseract':str(pytesseract.get_tesseract_version()),'concurrency':1,'warmup_images':0,'debug_crops_saved':False,'baseline_module_sha256':hashlib.sha256(args.baseline_module.read_bytes()).hexdigest()}
    (out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    (out/'fields.private.json').write_text(json.dumps(private,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Benchmark:',out.relative_to(ROOT));print(json.dumps(summary,indent=2));return 0


if __name__=='__main__':raise SystemExit(main())
