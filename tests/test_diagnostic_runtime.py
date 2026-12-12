"""Real Windows PowerShell5.1/process trees; no production Docker/DB writes."""
from pathlib import Path
import ctypes
from ctypes import wintypes
import json
import os
import shutil
import subprocess
import sys
import time

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from windows_job import ProcessTreeTimeout,run_in_job

pytestmark=pytest.mark.skipif(os.name!='nt',reason='Actual Windows PowerShell5.1 required')
PS=shutil.which('powershell.exe')


def run_ps(tmp_path,body):
    script=tmp_path/'runtime.ps1'
    script.write_text("$ErrorActionPreference='Stop'\n. '"+str(ROOT/'scripts/rollback_image.ps1')+"'\n"+body,encoding='utf-8-sig')
    result=subprocess.run([PS,'-NoProfile','-NonInteractive','-File',str(script)],
        cwd=tmp_path,capture_output=True,timeout=12)
    assert result.returncode==0,result.stderr.decode(errors='replace')
    assert 'DO_NOT_LOG_FAKE_SECRET' not in result.stdout.decode(errors='replace')
    return result.stdout.decode('utf-8-sig',errors='replace').strip()


def test_canonical_real_get_content_string_loses_ets_provider_metadata(tmp_path):
    text=run_ps(tmp_path,r'''
[IO.File]::WriteAllText((Join-Path $PWD 'tiny.log'),'inspect exit=0')
$line=Get-Content -LiteralPath (Join-Path $PWD 'tiny.log')
if ($line.PSObject.Properties.Name -notcontains 'PSDrive') { throw 'Fixture lacks real provider metadata' }
$clock=[Diagnostics.Stopwatch]::StartNew()
$json=ConvertTo-RollbackCanonicalJson $line
if ($json -cne '"inspect exit=0"' -or $clock.ElapsedMilliseconds -gt 2000) { throw 'String metadata was not stripped' }
if ($PSVersionTable.PSVersion.Major -ne 5 -or $PSVersionTable.PSVersion.Minor -ne 1) { throw 'PS5.1 required' }
Write-Output 'PASS'
''')
    assert text=='PASS'


@pytest.mark.parametrize('fixture',[
    "$x=@{}; $x.self=$x", # cycle
    "$x='leaf'; 1..40 | ForEach-Object {$x=@{child=$x}}", # deep graph
    "$x=New-Object object[] 5000", # wide graph
    "$x=Get-Item -LiteralPath $PWD", # arbitrary adapted object, not JSON
])
def test_canonical_rejects_unbounded_or_non_json_graphs(tmp_path,fixture):
    text=run_ps(tmp_path,fixture+r'''
$rejected=$false
try {$null=ConvertTo-RollbackCanonicalJson $x} catch {$rejected=$true}
if (-not $rejected) {throw 'Unsafe graph accepted'}
Write-Output 'PASS'
''')
    assert text=='PASS'


def test_canonical_preserves_null_empty_array_order_and_object_semantics(tmp_path):
    text=run_ps(tmp_path,r'''
if ((ConvertTo-RollbackCanonicalJson $null) -ceq (ConvertTo-RollbackCanonicalJson '')) {throw 'Null/empty collapsed'}
if ((ConvertTo-RollbackCanonicalJson @('a','b')) -ceq (ConvertTo-RollbackCanonicalJson @('b','a'))) {throw 'Array order lost'}
if ((ConvertTo-RollbackCanonicalJson ('{"z":1,"a":false}'|ConvertFrom-Json)) -cne (ConvertTo-RollbackCanonicalJson ('{"a":false,"z":1}'|ConvertFrom-Json))) {throw 'Object member order changed meaning'}
Write-Output 'PASS'
''')
    assert text=='PASS'


def is_running(pid):
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
    kernel.GetExitCodeProcess.restype=wintypes.BOOL
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.OpenProcess(0x1000,False,pid)
    if not handle:
        assert ctypes.get_last_error()==87,'Cannot verify owned child state'
        return False
    try:
        code=wintypes.DWORD()
        assert kernel.GetExitCodeProcess(handle,ctypes.byref(code))
        return code.value==259
    finally:
        kernel.CloseHandle(handle)


def test_job_timeout_kills_only_owned_real_powershell_tree(tmp_path):
    child=tmp_path/'sleeper.ps1'
    child.write_text('while ($true) {Start-Sleep -Seconds 1}',encoding='utf-8-sig')
    parent=tmp_path/'parent.ps1'
    parent.write_text(r'''
$child=Start-Process -WindowStyle Hidden -PassThru -FilePath (Join-Path $PSHOME 'powershell.exe') -ArgumentList @('-NoProfile','-NonInteractive','-File',('"'+(Join-Path $PSScriptRoot 'sleeper.ps1')+'"'))
[IO.File]::WriteAllText((Join-Path $PSScriptRoot 'child.pid'),[string]$child.Id)
while($true) {}
''',encoding='utf-8-sig')
    unrelated=subprocess.Popen([PS,'-NoProfile','-NonInteractive','-File',str(child)],
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    start=time.monotonic()
    try:
        with pytest.raises(ProcessTreeTimeout):
            run_in_job([PS,'-NoProfile','-NonInteractive','-File',str(parent)],timeout=3,cwd=tmp_path)
        assert time.monotonic()-start<9
        child_pid=int((tmp_path/'child.pid').read_text())
        assert not is_running(child_pid)
        assert unrelated.poll() is None,'Unrelated control process was affected'
    finally:
        unrelated.kill()
        unrelated.wait(timeout=5)


def test_supervisor_persists_failed_stage_after_real_cpu_timeout(tmp_path):
    scripts=tmp_path/'scripts'
    scripts.mkdir()
    for name in ('run_rollback_diagnostic.py','windows_job.py'):
        shutil.copy2(ROOT/'scripts'/name,scripts/name)
    (tmp_path/'.cache/rollout-fixture').mkdir(parents=True)
    (scripts/'inspect_rollback.ps1').write_text(r'''
param($RolloutDirectory,[switch]$Worker,$ReportPath)
@{status='IN_PROGRESS';stage='fixture-cpu-loop';environment_values_omitted=$true} | ConvertTo-Json | Set-Content -LiteralPath $ReportPath -Encoding UTF8
while($true) {}
''',encoding='utf-8-sig')
    result=subprocess.run([sys.executable,str(scripts/'run_rollback_diagnostic.py'),
        '--rollout-directory',str(tmp_path/'.cache/rollout-fixture'),'--timeout-seconds','2'],
        capture_output=True,timeout=10)
    assert result.returncode==2
    report,=(tmp_path/'.cache').glob('rollback-diagnostic-*.json')
    data=json.loads(report.read_text(encoding='utf-8-sig'))
    assert data['status']=='FAILED' and data['stage']=='fixture-cpu-loop'
    assert data['timed_out'] and data['owned_process_tree_terminated']
    assert data['error_type']=='ProcessTreeTimeout'
    assert 2000<=data['total_elapsed_ms']<9000 and data['timeout_seconds']==2


def test_complete_caught_preflight_exception_persists_failed_without_rollout(tmp_path):
    scripts=tmp_path/'scripts'
    scripts.mkdir()
    (tmp_path/'.cache').mkdir()
    for name in ('complete_revocation.ps1','rollback_image.ps1'):
        shutil.copy2(ROOT/'scripts'/name,scripts/name)
    wrapper=tmp_path/'caught.ps1'
    wrapper.write_text(r'''
function Get-Command {throw 'DO_NOT_LOG_FAKE_SECRET'}
& (Join-Path $PSScriptRoot 'scripts\complete_revocation.ps1') -Backup unused
''',encoding='utf-8-sig')
    result=subprocess.run([PS,'-NoProfile','-NonInteractive','-File',str(wrapper)],capture_output=True,timeout=12)
    assert result.returncode!=0
    report,=(tmp_path/'.cache').glob('deployment-result-*.json')
    text=report.read_text(encoding='utf-8-sig')
    data=json.loads(text)
    assert data['status']=='FAILED' and data['failed_stage']=='docker-preflight'
    assert data['timings'][-1]['failed']
    assert 'DO_NOT_LOG_FAKE_SECRET' not in text
    assert not list((tmp_path/'.cache').glob('rollout-*'))


def test_operation_lock_is_reentrant_on_same_thread(tmp_path):
    (tmp_path/'.cache').mkdir()
    text=run_ps(tmp_path,r'''
$a=Enter-RevocationOperation $PWD
$b=Enter-RevocationOperation $PWD
if ($a.References -ne 2) {throw 'Nested handle not reused'}
Exit-RevocationOperation $b
if ($a.Stream.SafeFileHandle.IsClosed) {throw 'Nested release closed outer lock'}
Exit-RevocationOperation $a
if ($a.Stream.CanWrite) {throw 'Final release left stream open'}
# .NET Framework may return null SafeFileHandle after Dispose; prove the
# cross-process exclusion is gone by reopening the file exclusively instead.
$reopened=[IO.File]::Open($a.Path,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
$reopened.Dispose()
Write-Output 'PASS'
''')
    assert text=='PASS'


def test_operation_lock_blocks_other_process_and_releases_on_process_exit(tmp_path):
    (tmp_path/'.cache').mkdir()
    helper=str(ROOT/'scripts/rollback_image.ps1').replace("'","''")
    holder=tmp_path/'hold.ps1'
    holder.write_text(". '"+helper+"'\n$a=Enter-RevocationOperation $PWD\n[IO.File]::WriteAllText((Join-Path $PWD 'locked'),'ready')\nStart-Sleep -Seconds 15",encoding='utf-8-sig')
    attempt=tmp_path/'attempt.ps1'
    attempt.write_text(". '"+helper+"'\ntry {$a=Enter-RevocationOperation $PWD;Exit-RevocationOperation $a;exit 0} catch {exit 2}",encoding='utf-8-sig')
    parent=subprocess.Popen([PS,'-NoProfile','-NonInteractive','-File',str(holder)],cwd=tmp_path,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        deadline=time.monotonic()+5
        while not (tmp_path/'locked').exists():
            assert time.monotonic()<deadline
            time.sleep(0.05)
        blocked=subprocess.run([PS,'-NoProfile','-NonInteractive','-File',str(attempt)],cwd=tmp_path,capture_output=True,timeout=5)
        assert blocked.returncode==2
    finally:
        parent.kill();parent.wait(timeout=5)
    released=subprocess.run([PS,'-NoProfile','-NonInteractive','-File',str(attempt)],cwd=tmp_path,capture_output=True,timeout=5)
    assert released.returncode==0


@pytest.mark.parametrize('code',[0,7])
def test_native_stderr_is_logged_and_real_exit_code_is_preserved(tmp_path,code):
    python=str(Path(sys.executable)).replace("'","''")
    native=tmp_path/'native_progress.py'
    native.write_text('import sys\nsys.stderr.write("normal progress\\n")\nsys.exit('+str(code)+')\n',encoding='utf-8')
    text=run_ps(tmp_path,"$ErrorActionPreference='Stop'\n"+
        "$result=Invoke-LoggedNativeCommand '"+python+"' @('"+str(native).replace("'","''")+"') (Join-Path $PWD 'native.log')\n"+
        'if ($result -ne '+str(code)+") {throw 'Native exit code changed'}\n"+
        "if ($ErrorActionPreference -ne 'Stop') {throw 'Preference not restored'}\n"+
        "if (-not ([IO.File]::ReadAllText((Join-Path $PWD 'native.log')).Contains('normal progress'))) {throw 'Stderr missing'}\nWrite-Output 'PASS'\nexit 0")
    assert text=='PASS'
