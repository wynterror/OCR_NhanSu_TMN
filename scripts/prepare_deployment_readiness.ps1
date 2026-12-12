param(
    [Parameter(Mandatory=$true)][string]$Backup,
    [Parameter(Mandatory=$true)][string]$RollbackReport,
    [Parameter(Mandatory=$true)][string]$RuntimeReport
)
# Record readiness only; this entry point cannot rebuild or migrate production.
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
. (Join-Path $PSScriptRoot 'rollback_image.ps1')
$operation=$null
try {
    $operation=Enter-RevocationOperation -WorkspaceRoot $root
    $active=@(Get-CimInstance Win32_Process -Filter "Name='powershell.exe' OR Name='pwsh.exe'" | Where-Object {
        $_.ProcessId -ne $PID -and $_.CommandLine -match '(?i)-File\s+["\x27]?(?:[^"\x27\r\n]*[\\/])?(?:complete_revocation|deploy_revocation)\.ps1(?:["\x27]?\s|$)'
    })
    if ($active.Count) {throw 'Legacy deployment process detected; readiness denied.'}
    $output=Join-Path $root ('.cache\deployment-readiness-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'-'+[guid]::NewGuid().ToString('N').Substring(0,8)+'.json')
    & (Join-Path $root '.venv\Scripts\python.exe') (Join-Path $PSScriptRoot 'check_readiness.py') --backup $Backup --rollback-report $RollbackReport --runtime-report $RuntimeReport --output $output
    if ($LASTEXITCODE -ne 0) {throw 'Readiness blocked; no deployment performed.'}
    Write-Output ('READY evidence: '+$output)
} finally {Exit-RevocationOperation $operation}
