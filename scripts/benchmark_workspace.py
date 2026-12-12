"""Local OCR benchmark; personnel output stays in private .cache, never DB.

The welcome fixture is SYNTHETIC, not evidence of real poster accuracy.
RSS sampling includes this Python process and child Tesseract on Windows.
"""
from pathlib import Path
from io import BytesIO
from time import perf_counter, sleep
from threading import Event, Thread
from hashlib import sha256
import ctypes
from ctypes import wintypes
import json
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.ocr import ocr_image_details
from app.document_processing import process_ocr_result
from app.parser import extract_article_1
from app.excel import build_workspace_xlsx
from PIL import Image, ImageDraw, ImageFont
import openpyxl


def process_rss():
    # Windows tasklist provides per-process working set; optional sampler is
    # deliberately isolated from OCR and no command line/ENV is collected.
    if os.name != 'nt':
        return None
    class Counters(ctypes.Structure):
        _fields_ = [('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)] + [(k,ctypes.c_size_t) for k in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
    kernel = ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    psapi = ctypes.WinDLL('psapi',use_last_error=True)
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
    # Child PIDs are found using Toolhelp32; never read command arguments.
    class Entry(ctypes.Structure):
        _fields_ = [('dwSize',wintypes.DWORD),('cntUsage',wintypes.DWORD),('th32ProcessID',wintypes.DWORD),('th32DefaultHeapID',ctypes.c_size_t),('th32ModuleID',wintypes.DWORD),('cntThreads',wintypes.DWORD),('th32ParentProcessID',wintypes.DWORD),('pcPriClassBase',wintypes.LONG),('dwFlags',wintypes.DWORD),('szExeFile',wintypes.WCHAR*260)]
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.Process32FirstW.argtypes = [wintypes.HANDLE,ctypes.POINTER(Entry)]
    kernel.Process32NextW.argtypes = [wintypes.HANDLE,ctypes.POINTER(Entry)]
    snapshot = kernel.CreateToolhelp32Snapshot(2,0)
    entry = Entry(); entry.dwSize = ctypes.sizeof(entry)
    parents = {}
    try:
        more = kernel.Process32FirstW(snapshot,ctypes.byref(entry))
        while more:
            parents[entry.th32ProcessID] = entry.th32ParentProcessID
            more = kernel.Process32NextW(snapshot,ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    selected = {os.getpid()}
    for _ in range(8):
        selected.update(pid for pid,parent in parents.items() if parent in selected)
    total = 0
    for pid in selected:
        handle = kernel.OpenProcess(0x410,False,pid)
        if not handle: continue
        try:
            counters = Counters(); counters.cb = ctypes.sizeof(counters)
            if psapi.GetProcessMemoryInfo(handle,ctypes.byref(counters),counters.cb):
                total += counters.WorkingSetSize
        finally: kernel.CloseHandle(handle)
    return total


def main():
    if not os.environ.get('TESSERACT_CMD'):
        os.environ['TESSERACT_CMD'] = shutil.which('tesseract') or r'C:\Program Files\Tesseract-OCR\tesseract.exe'
    out = ROOT / '.cache' / ('workspace-benchmark-' + __import__('uuid').uuid4().hex)
    out.mkdir(parents=True)
    font = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 42)
    poster = Image.new('RGB',(1800,950),'white')
    draw = ImageDraw.Draw(poster)
    for n,line in enumerate(['CHÀO MỪNG NHÂN SỰ MỚI','ANH: Trần Minh Kiểm Thử','Chức vụ: Kỹ sư QA - QC','Ngày gia nhập Tân Minh Nhân: 20/11/2026','Ngày sinh: 01/01/1990','DỮ LIỆU GIẢ LẬP - KHÔNG PHẢI POSTER THẬT']):
        draw.text((75,90+n*110),line,font=font,fill='black')
    poster.save(out/'synthetic-welcome.png')
    results=[]
    for name,path,synthetic in [('transfer',ROOT/'Data/anh.jpg',False),('welcome',out/'synthetic-welcome.png',True)]:
        stop, samples = Event(), []
        def sample():
            while not stop.is_set():
                try: samples.append(process_rss())
                except Exception: pass
                stop.wait(.05)
        thread=Thread(target=sample,daemon=True);thread.start()
        started=perf_counter()
        with Image.open(path) as image:
            ocr=ocr_image_details(image)
            result=process_ocr_result(ocr,image_height=image.height*ocr.scale,image=image)
        elapsed=perf_counter()-started
        stop.set();thread.join(2)
        if name=='transfer':
            old=extract_article_1(ocr.text,ocr_words=ocr.words)
            assert old.fields==result.fields and old.article1_text==result.article1_text
        record={**result.fields,'document_type':result.classification.document_type,'classification_status':result.classification.classification_status,'status':result.status}
        archive=build_workspace_xlsx([record]);(out/(name+'.xlsx')).write_bytes(archive)
        workbook=openpyxl.load_workbook(BytesIO(archive))
        assert workbook.sheetnames==['Bổ nhiệm','Điều chuyển','Nhân viên mới']
        workbook.close()
        private={'ocr_text':ocr.text,'article1_text':result.article1_text,'fields':result.fields,'classification':result.classification.to_dict(),'status':result.status,'warnings':result.warnings}
        (out/(name+'.private.json')).write_text(json.dumps(private,ensure_ascii=False,indent=2),encoding='utf-8')
        results.append({'sample':name,'synthetic':synthetic,'sha256':sha256(path.read_bytes()).hexdigest(),'document_type':record['document_type'],'status':result.status,'timings':result.metrics,'wall_seconds':round(elapsed,3),'sampled_peak_python_children_rss_mib':round(max(x for x in samples if x)/1048576,2) if any(samples) else None,'sampling_ms':50,'fields_present':{k:bool(v) for k,v in result.fields.items()}})
    (out/'summary.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Private benchmark:',out.relative_to(ROOT));print(json.dumps(results,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
