"""Attest the OCR runtime without reading or logging application credentials."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json,os,re,subprocess
import PIL,pytesseract
from app.ocr import configure_tesseract

ROOT=Path(__file__).resolve().parents[1]


def file_digest(path):
    value=sha256()
    with Path(path).open('rb') as source:
        for block in iter(lambda:source.read(1024*1024),b''):value.update(block)
    return value.hexdigest()


def runtime_metadata():
    configure_tesseract();cmd=pytesseract.pytesseract.tesseract_cmd
    def call(flag):
        value=subprocess.run([cmd,flag],capture_output=True,text=True,timeout=10)
        if value.returncode:raise RuntimeError('OCR runtime inspection failed')
        return value.stdout+value.stderr
    lines=call('--version').splitlines()
    match=re.search(r'in "([^"]+)"',call('--list-langs'))
    if not match:raise RuntimeError('Effective OCR model directory unavailable')
    general=Path(match[1])
    directories={'general':general,'employee':Path(os.getenv('EMPLOYEE_TESSDATA_DIR',str(ROOT/'ocr_models/employee'))),'fast':ROOT/'ocr_models/fast'}
    models={profile:{lang:file_digest(directory/(lang+'.traineddata')) for lang in (('vie',) if profile=='fast' else ('vie','eng'))} for profile,directory in directories.items()}
    return {'tesseract':lines[0].strip(),'leptonica':next((s.strip() for s in lines if 'leptonica-' in s),None),
        'pillow':PIL.__version__,'pytesseract':pytesseract.__version__,'models':models}


def verify_metadata(actual,expected):
    return [key for key in expected if actual.get(key)!=expected[key]]


@lru_cache(maxsize=1)
def certified_runtime():
    actual=runtime_metadata()
    expected=json.loads((ROOT/'app/ocr_runtime_manifest.json').read_text(encoding='utf-8'))
    mismatches=verify_metadata(actual,expected)
    if mismatches and os.getenv('OCR_RUNTIME_ENFORCE')=='1':
        raise RuntimeError('Uncertified OCR runtime: '+','.join(mismatches))
    return {'verified':not mismatches,'mismatches':mismatches,'fingerprint':sha256(json.dumps(actual,sort_keys=True).encode()).hexdigest(),'metadata':actual}


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    result=certified_runtime();print(json.dumps(result,indent=2))
    raise SystemExit(0 if not args.verify or result['verified'] else 2)
