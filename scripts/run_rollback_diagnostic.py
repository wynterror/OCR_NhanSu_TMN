"""Read-only rollback inspection supervised by a private Windows Job timeout."""
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
import argparse
import json
import shutil
import time

from windows_job import ProcessTreeTimeout, run_in_job

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rollout-directory',required=True)
    parser.add_argument('--timeout-seconds',type=int,default=90)
    parser.add_argument('--result-file',type=Path)
    args=parser.parse_args()
    if not 2 <= args.timeout_seconds <= 600:
        parser.error('Timeout must be between 2 and 600 seconds')
    directory=Path(args.rollout_directory).resolve()
    if not directory.is_relative_to((ROOT/'.cache').resolve()) or not directory.name.startswith('rollout-'):
        parser.error('Expected rollout directory under workspace .cache')
    if args.result_file and not args.result_file.resolve().is_relative_to((ROOT/'.cache').resolve()):
        parser.error('Result pointer must stay under workspace .cache')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    destination=ROOT/'.cache'/f'rollback-diagnostic-{stamp}-{uuid4().hex[:8]}.json'
    report={'status':'IN_PROGRESS','stage':'start-worker','environment_values_omitted':True,
            'production_deployment':False,'production_record_writes':False}
    destination.write_text(json.dumps(report,indent=2),encoding='utf-8')
    started=time.monotonic()
    try:
        powershell=shutil.which('powershell.exe')
        if not powershell:
            raise RuntimeError('Windows PowerShell unavailable')
        code,pid,elapsed=run_in_job([powershell,'-NoProfile','-NonInteractive','-File',
            str(ROOT/'scripts/inspect_rollback.ps1'),'-RolloutDirectory',str(directory),
            '-Worker','-ReportPath',str(destination)],timeout=args.timeout_seconds,cwd=ROOT)
        report=json.loads(destination.read_text(encoding='utf-8-sig'))
        report.update(worker_exit_code=code,worker_pid=pid,total_elapsed_ms=elapsed)
        if code or not report.get('diagnostic_completed'):
            report['status']='FAILED'
        if report.get('status')!='PASS':
            report['status']='FAILED'
    except (Exception,KeyboardInterrupt) as error:
        try:
            report=json.loads(destination.read_text(encoding='utf-8-sig'))
        except (ValueError,OSError):
            pass
        report.update(status='FAILED',diagnostic_completed=False,error_type=type(error).__name__)
        if isinstance(error,ProcessTreeTimeout):
            report.update(timed_out=True,owned_process_tree_terminated=True)
    finally:
        report['total_elapsed_ms']=round((time.monotonic()-started)*1000)
        report['timeout_seconds']=args.timeout_seconds
        destination.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        if args.result_file:
            args.result_file.write_text(json.dumps({'report':str(destination)}),encoding='utf-8')
    print('Diagnostic:',report['status'],'stage='+report.get('stage','unknown'))
    print('Sanitized report:',destination)
    return 0 if report['status']=='PASS' else 2


if __name__=='__main__':
    raise SystemExit(main())
