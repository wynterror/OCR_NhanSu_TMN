"""Actual Windows PowerShell 5.1 execution with a fake Docker function only.

The deployment gate fragment is read from the real operator script. No Docker,
HTTP, PostgreSQL, image commit, or production deployment is performed here.
"""
from pathlib import Path
import json
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
OLD_IMAGE = 'sha256:' + 'a' * 64
COMMIT_IMAGE = 'sha256:' + 'c' * 64
SECRET = 'DO_NOT_LOG_FAKE_DATABASE_PASSWORD'

HARNESS = r'''
param([string]$Project, [string]$Work, [string]$Scenario)
$ErrorActionPreference = 'Stop'
. (Join-Path $Project 'scripts\rollback_image.ps1')
$global:calls = @()
$global:tagged = $false
$global:committed = $false
$global:sourceReads = 0
$appId = 'b' * 64
$oldImage = 'sha256:' + ('a' * 64)
$rollbackTag = 'ocr-quyet-dinh:before-revocation-test'
$rolloutRoot = $Work
$dockerCommand = 'Mock-Docker'
$dbId = 'd' * 64
$dbMounts = @()
$appMounts = @()
$dbPorts = @{}
$Backup = 'fake-private-backup'
$pythonCommand='Mock-DeploymentCheck'
function Mock-DeploymentCheck {
    if ($args[0] -ne 'scripts/check_deployment.py') {throw 'Unexpected non-read-only Python command'}
    $global:LASTEXITCODE=0
    if ($Scenario -eq 'data-changed-before-build') {$global:LASTEXITCODE=2}
}
$global:config = [pscustomobject]@{
    Image = 'old-app:latest'; Cmd = @('uvicorn', 'app.main:app', '--host', '0.0.0.0')
    Entrypoint = $null; WorkingDir = '/app'; User = ''; ExposedPorts = @{ '8000/tcp' = @{} }
    Volumes = $null; StopSignal = ''; Healthcheck = $null
    Env = @('DATABASE_PASSWORD=DO_NOT_LOG_FAKE_DATABASE_PASSWORD'); Labels = @{}
}
if ($Scenario -eq 'commit-object-order') {
    $global:config.Healthcheck = [pscustomobject][ordered]@{Test=@('CMD','python','--version');Interval=1000000000;Timeout=500000000}
}
function Mock-Docker {
    $arguments = @($args)
    $global:calls += ,$arguments
    $global:LASTEXITCODE = 0
    if ($arguments[0] -eq 'context') { Write-Output 'desktop-linux-test'; return }
    if ($arguments[0] -eq 'version') { Write-Output 'test-engine'; return }
    if ($arguments[0] -eq 'info') { Write-Output '[["driver-type","test-snapshotter"]]'; return }
    if ($arguments[0] -eq 'container' -and $arguments[1] -eq 'inspect') {
        if ($arguments[-1] -eq ('9' * 64)) {
            $probeConfig=($global:config | ConvertTo-Json -Depth 20) | ConvertFrom-Json
            $probeConfig.Image=$rollbackTag
            $probeConfig.Labels=@{'ocr.rollback.source-container'=$appId}
            @{Id=('9' * 64);Image=('sha256:' + ('c' * 64));State=@{Running=$false;Status='created'};Config=$probeConfig} | ConvertTo-Json -Depth 20 -Compress
            return
        }
        $global:sourceReads++
        $running = -not ($Scenario -eq 'container-stopped' -and $global:sourceReads -gt 1)
        @{ Id=$appId; Image=$oldImage; State=@{Running=$running;Paused=$false};Config=$global:config } | ConvertTo-Json -Depth 20 -Compress
        return
    }
    if ($arguments[0] -eq 'image' -and $arguments[1] -eq 'inspect') {
        $reference = $arguments[-1]
        if ($reference -eq $rollbackTag) {
            if ($Scenario -eq 'tag-exists') {
                @{Id=$oldImage;Os='linux';Config=$global:config} | ConvertTo-Json -Depth 20 -Compress
                return
            }
            if ($global:committed) {
                if ($Scenario -eq 'commit-uninspectable') { $global:LASTEXITCODE=1; return }
                $copy = ($global:config | ConvertTo-Json -Depth 20) | ConvertFrom-Json
                $copy.Labels = @{ 'ocr.rollback.source-container' = $appId }
                if ($Scenario -eq 'commit-wrong-label') { $copy.Labels = @{ 'ocr.rollback.source-container' = ('f' * 64) } }
                if ($Scenario -eq 'commit-wrong-command') { $copy.Cmd = @('wrong-command') }
                if ($Scenario -eq 'commit-wrong-environment') { $copy.Env = @('DATABASE_PASSWORD=wrong') }
                if ($Scenario -eq 'commit-object-order') { $copy.Healthcheck = [pscustomobject][ordered]@{Timeout=500000000;Interval=1000000000;Test=@('CMD','python','--version')} }
                if ($Scenario -eq 'commit-effective-default') { $copy.StopSignal=$null }
                if ($Scenario -in @('commit-effective-user','commit-wrong-user')) { $copy.User=$null }
                $committedImageId = if ($Scenario -eq 'commit-id-mismatch') { 'sha256:' + ('e' * 64) } else { 'sha256:' + ('c' * 64) }
                @{Id=$committedImageId;Os='linux';Architecture='amd64';Config=$copy;Created='2026-11-18T01:00:00Z';Size=123} | ConvertTo-Json -Depth 20 -Compress
                return
            }
            if ($global:tagged) {
                $id = if ($Scenario -eq 'tag-verification-mismatch') { 'sha256:' + ('e' * 64) } else { $oldImage }
                @{Id=$id;Os='linux';Architecture='amd64';Config=$global:config;Created='2026-11-18T01:00:00Z';Size=123} | ConvertTo-Json -Depth 20 -Compress
                return
            }
        } elseif ($Scenario -in @('tag-success','tag-command-failure','tag-verification-mismatch')) {
            @{Id=$oldImage;Os='linux';Architecture='amd64';Config=$global:config;Size=123} | ConvertTo-Json -Depth 20 -Compress
            return
        } elseif ($reference -eq 'old-app:latest' -and $Scenario -in @('reference-success','moved-reference')) {
            $id = if ($Scenario -eq 'moved-reference') { 'sha256:' + ('e' * 64) } else { $oldImage }
            @{Id=$id;Os='linux';Architecture='amd64';Config=$global:config;Size=123} | ConvertTo-Json -Depth 20 -Compress
            return
        }
        $global:LASTEXITCODE = 1
        Write-Error 'No such image; DO_NOT_LOG_FAKE_DATABASE_PASSWORD' -ErrorAction Continue
        return
    }
    if ($arguments[0] -eq 'image' -and $arguments[1] -eq 'tag') {
        if ($Scenario -eq 'tag-command-failure') { $global:LASTEXITCODE=1; return }
        $global:tagged=$true
        return
    }
    if ($arguments[0] -eq 'commit') {
        if ($Scenario -eq 'commit-failure') { $global:LASTEXITCODE=1; Write-Error 'Synthetic commit failure' -ErrorAction Continue; return }
        $global:committed=$true
        Write-Output ('sha256:' + ('c' * 64))
        return
    }
    if ($arguments[0] -eq 'create' -and $Scenario -in @('commit-effective-default','commit-effective-user')) { Write-Output ('9' * 64); return }
    if ($arguments[0] -eq 'compose' -and $arguments[1] -eq 'ps') { Write-Output $appId; return }
    if ($arguments[0] -eq 'compose' -and $arguments[1] -eq 'config') { return }
    if ($arguments[0] -eq 'compose' -and $arguments[1] -eq 'up') { return }
    throw 'Unexpected fake Docker command'
}
function Invoke-DockerRead { param([string[]]$DockerArguments) return (& Mock-Docker @DockerArguments) }
$tokens=$null
$parseErrors=$null
$ast = [System.Management.Automation.Language.Parser]::ParseFile((Join-Path $Project 'scripts\deploy_revocation.ps1'),[ref]$tokens,[ref]$parseErrors)
if ($parseErrors.Count) { throw 'Deployment PowerShell parse error' }
# Run the ACTUAL rollout gate, metadata save and build-command fragment, with
# every Docker invocation replaced by Mock-Docker. Exclude health HTTP polling.
$selected=@()
$capture=$false
$statements=$ast.EndBlock.Statements
$mainTry=@($statements | Where-Object {$_ -is [System.Management.Automation.Language.TryStatementAst]})
if ($mainTry.Count) { $statements=$mainTry[0].Body.Statements }
foreach ($statement in $statements) {
    $text=$statement.Extent.Text
    if ($text.StartsWith('$rollback = New-VerifiedRollbackImage')) { $capture=$true }
    if ($capture -and $text.StartsWith('$ready =')) { break }
    if ($capture) { $selected += $text }
}
if (-not $selected.Count) { throw 'Deployment gate fragment missing' }
$failed=$false
$message=''
try { & ([scriptblock]::Create(($selected -join "`n"))) | Out-Null } catch { $failed=$true; $message=$_.Exception.Message }
$metadata=$null
$metadataFile=Join-Path $Work 'rollback-image.private.json'
if (Test-Path -LiteralPath $metadataFile) { $metadata=Get-Content -LiteralPath $metadataFile -Raw -Encoding UTF8 | ConvertFrom-Json }
$report=@{ failed=$failed; message=$message; metadata=$metadata; calls=$global:calls; powershell=$PSVersionTable.PSVersion.ToString() }
$report | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath (Join-Path $Work 'result.json') -Encoding UTF8
'''


def run_scenario(tmp_path, scenario):
    powershell = shutil.which('powershell.exe')
    if not powershell:
        pytest.skip('Windows PowerShell 5.1 unavailable')
    wrapper = tmp_path / 'harness.ps1'
    wrapper.write_text(HARNESS, encoding='utf-8-sig')
    result = subprocess.run([powershell, '-NoProfile', '-NonInteractive', '-File', str(wrapper),
                             '-Project', str(ROOT), '-Work', str(tmp_path), '-Scenario', scenario],
                            capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr.decode(errors='replace')
    report = json.loads((tmp_path / 'result.json').read_text(encoding='utf-8-sig'))
    assert report['powershell'].startswith('5.1.')
    assert SECRET not in result.stdout.decode(errors='replace')
    assert SECRET not in result.stderr.decode(errors='replace')
    for path in tmp_path.glob('*.json'):
        assert SECRET not in path.read_text(encoding='utf-8-sig')
    assert SECRET not in (tmp_path / 'rollback.private.log').read_text(encoding='utf-8-sig')
    commands = report['calls']
    assert not any(call[0] in ('export', 'import', 'push', 'rm', 'rmi', 'stop') for call in commands)
    return report


@pytest.mark.parametrize('scenario,method', [
    ('tag-success', 'tag'), ('reference-success', 'tag'),
    ('missing-image', 'commit'), ('moved-reference', 'commit'),
    ('tag-command-failure', 'commit'), ('tag-verification-mismatch', 'commit'),
    ('commit-object-order', 'commit'),
    ('commit-effective-default', 'commit'),
    ('commit-effective-user', 'commit'),
])
def test_verified_rollback_allows_build_only_after_image_and_metadata_checks(tmp_path, scenario, method):
    report = run_scenario(tmp_path, scenario)
    assert not report['failed'], report['message']
    metadata = report['metadata']
    assert metadata['verified'] and metadata['method'] == method
    assert metadata['image_id'] == (OLD_IMAGE if method == 'tag' else COMMIT_IMAGE)
    assert metadata['environment_values_omitted'] and metadata['local_only']
    assert not metadata['mounted_data_included']
    commands = report['calls']
    build_index = next(i for i, call in enumerate(commands) if call[:2] == ['compose', 'up'])
    assert any(call[:2] == ['image', 'inspect'] and call[-1] == metadata['tag'] for call in commands[:build_index])
    if method == 'tag':
        assert not any(call[0] == 'commit' for call in commands)
    else:
        commit = next(call for call in commands if call[0] == 'commit')
        assert commit[-2] == 'b' * 64
        assert '--no-pause' not in commit
    if scenario == 'moved-reference':
        assert not any(call[:2] == ['image', 'tag'] for call in commands)
    if scenario == 'commit-object-order':
        checks = json.loads((tmp_path / 'rollback-verification.private.json').read_text(encoding='utf-8-sig'))
        assert checks['representation_only_startup_fields'] == ['Healthcheck']
        assert checks['different_startup_fields'] == []
    if scenario in ('commit-effective-default','commit-effective-user'):
        checks = json.loads((tmp_path / 'rollback-verification.private.json').read_text(encoding='utf-8-sig'))
        assert checks['different_startup_fields'] == (['StopSignal'] if scenario=='commit-effective-default' else ['User'])
        assert checks['effective_container_proof']['passed']
        assert checks['effective_container_proof']['probe_never_started']
        create = next(call for call in commands if call[0] == 'create')
        assert create[create.index('--network') + 1] == 'none' and '--read-only' in create
        labels=[create[i+1] for i,value in enumerate(create[:-1]) if value=='--label']
        assert any(value.startswith('com.docker.compose.project=ocr-rollback-probe-') for value in labels)
        assert 'com.docker.compose.service=effective-config-probe' in labels
        assert not any(call[0] == 'start' for call in commands)


@pytest.mark.parametrize('scenario', [
    'commit-failure', 'commit-uninspectable', 'commit-wrong-command',
    'commit-wrong-environment', 'commit-wrong-label', 'commit-id-mismatch', 'container-stopped', 'tag-exists', 'commit-wrong-user',
])
def test_invalid_rollback_stops_actual_deployment_gate_before_build(tmp_path, scenario):
    report = run_scenario(tmp_path, scenario)
    assert report['failed']
    assert report['metadata'] is None
    assert not (tmp_path / 'before.json').exists()
    assert not any(call[:2] == ['compose', 'up'] for call in report['calls'])
    verification = tmp_path / 'rollback-verification.private.json'
    if verification.is_file():
        checks = json.loads(verification.read_text(encoding='utf-8-sig'))
        assert not checks['passed'] and checks['environment_values_omitted']
        if scenario == 'commit-wrong-label':
            assert not checks['source_container_label_matches']
            assert checks['image_id_matches_commit_output'] and checks['startup_and_environment_match']
        if scenario == 'commit-id-mismatch':
            assert not checks['image_id_matches_commit_output']
            assert checks['source_container_label_matches'] and checks['startup_and_environment_match']
        if scenario == 'commit-wrong-command':
            assert checks['different_startup_fields'] == ['Cmd']
        if scenario == 'commit-wrong-environment':
            assert not checks['environment_matches'] and checks['different_startup_fields'] == []
        if scenario == 'commit-wrong-user':
            assert checks['different_startup_fields']==['User']
            assert not checks['effective_container_proof']['passed']


def test_new_data_after_verified_snapshot_stops_before_rebuild(tmp_path):
    report=run_scenario(tmp_path,'data-changed-before-build')
    assert report['failed'] and report['metadata']['verified']
    assert not (tmp_path/'before.json').exists()
    assert not any(call[:2]==['compose','up'] for call in report['calls'])


@pytest.mark.parametrize('scenario', ['commit-wrong-command', 'commit-wrong-environment'])
def test_diagnostic_inspects_existing_snapshot_read_only_without_environment_values(tmp_path, scenario):
    powershell = shutil.which('powershell.exe')
    if not powershell:
        pytest.skip('Windows PowerShell5.1 unavailable')
    project = tmp_path / 'project'
    scripts = project / 'scripts'
    scripts.mkdir(parents=True)
    for name in ('rollback_image.ps1', 'inspect_rollback.ps1'):
        shutil.copy2(ROOT / 'scripts' / name, scripts / name)
    work = project / '.cache' / 'rollout-test'
    work.mkdir(parents=True)
    # Actual PS5.1 Get-Content attaches provider metadata to these strings.
    # This used to hang final ConvertTo-Json -Depth20 despite tiny log content.
    (work / 'rollback.private.log').write_text('source-container exit=0\nverify-committed-image exit=0\nnot a diagnostic line\n',encoding='utf-8')
    wrapper = tmp_path / 'diagnostic-harness.ps1'
    setup = HARNESS.split('$tokens=$null')[0]
    setup += r'''
function Get-Command {
    param([string]$Name, [string]$ErrorAction)
    if ($Name -ne 'docker') { throw 'Only fake Docker lookup allowed' }
    return [pscustomobject]@{Source='Mock-Docker'}
}
$global:committed=$true
& (Join-Path $Project 'scripts\inspect_rollback.ps1') -RolloutDirectory $Work -Worker -ReportPath (Join-Path $Project '.cache\rollback-diagnostic-test.json')
@{calls=$global:calls} | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath (Join-Path $Work 'calls.json') -Encoding UTF8
'''
    wrapper.write_text(setup, encoding='utf-8-sig')
    result = subprocess.run([powershell, '-NoProfile', '-NonInteractive', '-File', str(wrapper),
        '-Project', str(project), '-Work', str(work), '-Scenario', scenario], capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr.decode(errors='replace')
    report_file, = (project / '.cache').glob('rollback-diagnostic-*.json')
    text = report_file.read_text(encoding='utf-8-sig')
    assert SECRET not in text and SECRET not in result.stdout.decode(errors='replace')
    report = json.loads(text)
    assert not report['production_deployment'] and not report['production_record_writes']
    assert report['environment_values_omitted'] and report['image_inspect_passed']
    assert not report['legacy_startup_verification_passed']
    assert report['source_label_matches']
    assert report['status']=='PASS' and report['diagnostic_completed']
    assert report['original_stage_exit_codes']==['source-container exit=0','verify-committed-image exit=0']
    assert 'PSProvider' not in text and 'PSDrive' not in text
    assert report['startup_fields']['Cmd']['raw_json_equal'] == (scenario != 'commit-wrong-command')
    assert report['environment_equal'] == (scenario != 'commit-wrong-environment')
    calls = json.loads((work / 'calls.json').read_text(encoding='utf-8-sig'))['calls']
    assert not any(call[0] in ('commit', 'tag', 'rm', 'export', 'import', 'push') for call in calls)
    assert not any(call[:2] == ['compose', 'up'] for call in calls)
