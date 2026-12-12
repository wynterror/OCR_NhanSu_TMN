param([Parameter(Mandatory = $true)][string]$Backup, [string]$Readiness, [string]$CandidateProof)
# Operator entry point. No database/volume deletion, restore, or sample live edits.
$ErrorActionPreference = 'Stop'
$workspaceRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $workspaceRoot
$dockerCommand = (Get-Command docker -ErrorAction Stop).Source
$pythonCommand = Join-Path $workspaceRoot '.venv\Scripts\python.exe'
. (Join-Path $PSScriptRoot 'rollback_image.ps1')
$operation=$null
try {
$operation=Enter-RevocationOperation -WorkspaceRoot $workspaceRoot
if (-not $Readiness) {throw 'READY evidence required; no deployment.'}
& $pythonCommand scripts/check_readiness.py --report $Readiness
if ($LASTEXITCODE -ne 0) {throw 'Readiness guard failed; app unchanged.'}
$candidateImage=$null
if ($CandidateProof) {
    $candidateCheck=Invoke-LoggedNativeCommand $pythonCommand @('scripts/check_candidate_proof.py','--report',$CandidateProof,'--readiness',$Readiness) (Join-Path $workspaceRoot '.cache\candidate-proof-check.private.log')
    if ($candidateCheck -ne 0) {throw 'Private candidate verification failed; app unchanged.'}
    $candidateImage=(Get-Content -LiteralPath $CandidateProof -Raw -Encoding UTF8 | ConvertFrom-Json).candidate_image_id
}
& $pythonCommand scripts/check_deployment.py --phase before --backup $Backup
if ($LASTEXITCODE -ne 0) { throw 'Before-deployment verification failed; app unchanged.' }

function Invoke-DockerRead {
    param([string[]]$DockerArguments)
    $result = & $dockerCommand @DockerArguments
    if ($LASTEXITCODE -ne 0) { throw 'Docker inspection failed; app unchanged.' }
    return ($result -join "`n").Trim()
}

& $dockerCommand compose config -q
if ($LASTEXITCODE -ne 0) { throw 'Compose validation failed; app unchanged.' }
$appId = Invoke-DockerRead @('compose', 'ps', '-q', 'app')
$dbId = Invoke-DockerRead @('compose', 'ps', '-q', 'db')
if ($appId -notmatch '^[a-f0-9]{64}$' -or $dbId -notmatch '^[a-f0-9]{64}$') { throw 'Expected one running app and DB.' }
$appState = (Invoke-DockerRead @('inspect', '--format', '{{json .State}}', $appId)) | ConvertFrom-Json
$dbState = (Invoke-DockerRead @('inspect', '--format', '{{json .State}}', $dbId)) | ConvertFrom-Json
if (-not $appState.Running -or -not $dbState.Running -or $dbState.Health.Status -ne 'healthy') { throw 'App/DB runtime is not ready.' }
$appMounts = @((Invoke-DockerRead @('inspect', '--format', '{{json .Mounts}}', $appId)) | ConvertFrom-Json)
$dbMounts = @((Invoke-DockerRead @('inspect', '--format', '{{json .Mounts}}', $dbId)) | ConvertFrom-Json)
$appStorage = @($appMounts | Where-Object { $_.Destination -eq '/app/storage' })
$dbStorage = @($dbMounts | Where-Object { $_.Destination -eq '/var/lib/postgresql/data' })
if ($appStorage.Count -ne 1 -or $appStorage[0].Type -ne 'bind' -or $dbStorage.Count -ne 1 -or $dbStorage[0].Type -ne 'volume') { throw 'Unexpected storage mounts; app unchanged.' }
$normalizedSource = $appStorage[0].Source.Replace('\', '/').ToLowerInvariant().TrimEnd('/')
$expectedSource = (Join-Path $workspaceRoot 'storage').Replace('\', '/').ToLowerInvariant().TrimEnd('/')
$linuxSource = '/run/desktop/mnt/host/' + $expectedSource.Substring(0, 1) + $expectedSource.Substring(2)
$hostMntSource = '/host_mnt/' + $expectedSource.Substring(0, 1) + $expectedSource.Substring(2)
if ($normalizedSource -notin @($expectedSource, $linuxSource, $hostMntSource)) { throw 'App storage is not this workspace; app unchanged.' }
$dbPorts = (Invoke-DockerRead @('inspect', '--format', '{{json .NetworkSettings.Ports}}', $dbId)) | ConvertFrom-Json
if (@($dbPorts.'5432/tcp' | Where-Object { $_.HostIp -ne '127.0.0.1' }).Count) { throw 'DB has a non-localhost published port; stop for review.' }
$oldImage = Invoke-DockerRead @('inspect', '--format', '{{.Image}}', $appId)
if ($oldImage -notmatch '^sha256:[a-f0-9]{64}$') { throw 'Unexpected app image identity.' }
$stamp = (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + ([guid]::NewGuid().ToString('N').Substring(0, 8))
$rolloutRoot = Join-Path $workspaceRoot ('.cache\rollout-' + $stamp)
New-Item -ItemType Directory -Path $rolloutRoot -ErrorAction Stop | Out-Null
Protect-RolloutDirectory -Path $rolloutRoot
$rollbackTag = 'ocr-quyet-dinh:before-revocation-' + $stamp
$rollback = New-VerifiedRollbackImage -DockerCommand $dockerCommand -AppContainerId $appId -RollbackTag $rollbackTag -MetadataDirectory $rolloutRoot
if (-not $rollback.verified -or -not (Test-Path -LiteralPath (Join-Path $rolloutRoot 'rollback-image.private.json'))) { throw 'Verified rollback metadata missing; app unchanged.' }
if ((Invoke-DockerRead @('compose', 'ps', '-q', 'app')) -ne $appId) { throw 'App container changed during rollback snapshot; refusing rebuild.' }
& $pythonCommand scripts/check_deployment.py --phase before --backup $Backup
if ($LASTEXITCODE -ne 0) {throw 'Data changed during rollback snapshot; app unchanged.'}
@{ app_id = $appId; db_id = $dbId; image = $oldImage; rollback_image = $rollbackTag; rollback_image_id = $rollback.image_id; rollback_method = $rollback.method; app_mounts = $appMounts; db_mounts = $dbMounts; db_ports = $dbPorts; backup = $Backup } | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $rolloutRoot 'before.json') -Encoding UTF8
Write-Output ('Verified backup and mounts. Retained rollback image: ' + $rollbackTag)
if ($candidateImage) {
    $override=Join-Path $rolloutRoot 'candidate.private.yml'
    @('services:','  app:',('    image: "'+$candidateImage+'"')) | Set-Content -LiteralPath $override -Encoding UTF8
    $buildExit=Invoke-LoggedNativeCommand $dockerCommand @('compose','-f','docker-compose.yml','-f',$override,'up','-d','--no-build','--pull','never','--no-deps','app') (Join-Path $rolloutRoot 'build.private.log')
} else {
    $buildExit=Invoke-LoggedNativeCommand $dockerCommand @('compose','up','-d','--build','--no-deps','app') (Join-Path $rolloutRoot 'build.private.log')
}
if ($buildExit -ne 0) { throw ('App build/update failed. Keep DB/volumes. Review private log: ' + $rolloutRoot) }
$ready = $false
for ($attempt = 0; $attempt -lt 60; $attempt++) {
    try {
        $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8001/api/health' -TimeoutSec 3
        $schema = Invoke-RestMethod -Uri 'http://127.0.0.1:8001/openapi.json' -TimeoutSec 3
        if ($health.database -eq 'postgresql:ok' -and $health.ocr -eq 'ready' -and $schema.paths.PSObject.Properties.Name -contains '/api/documents/{doc_id}/revoke') { $ready = $true; break }
    } catch { }
    Start-Sleep -Seconds 1
}
if (-not $ready) { throw ('New app is not ready. Do not reset DB. Rollback metadata: ' + $rolloutRoot) }
$dbIdAfter = Invoke-DockerRead @('compose', 'ps', '-q', 'db')
$dbMountsAfter = @((Invoke-DockerRead @('inspect', '--format', '{{json .Mounts}}', $dbIdAfter)) | ConvertFrom-Json)
$dbStorageAfter = @($dbMountsAfter | Where-Object { $_.Destination -eq '/var/lib/postgresql/data' })
if ($dbIdAfter -ne $dbId -or $dbStorageAfter.Count -ne 1 -or $dbStorageAfter[0].Name -ne $dbStorage[0].Name) { throw 'Unexpected DB/container/volume change. Stop and review.' }
if ($candidateImage) {
    $actualImage=Invoke-DockerRead @('container','inspect','--format','{{.Image}}',(Invoke-DockerRead @('compose','ps','-q','app')))
    if ($actualImage -ne $candidateImage) {throw 'Live image differs from privately tested candidate; preserve data and inspect rollback metadata.'}
    & $pythonCommand scripts/check_deployment.py --phase after --backup $Backup --read-only
} else {
    & $pythonCommand scripts/check_deployment.py --phase after --backup $Backup
}
if ($LASTEXITCODE -ne 0) { throw ('Post-deployment check failed. Preserve current data; inspect reports and ' + $rolloutRoot) }
if ($candidateImage) {
    # Plain Compose up uses the project's default build tag. Keep it pointed
    # at the accepted image so a later recreate cannot load the stale build.
    $labels=(Invoke-DockerRead @('inspect','--format','{{json .Config.Labels}}',(Invoke-DockerRead @('compose','ps','-q','app')))) | ConvertFrom-Json
    $project=$labels.'com.docker.compose.project'
    if ($project -notmatch '^[a-z0-9][a-z0-9_-]*$') { throw 'Unexpected Compose project label.' }
    $defaultTag=$project+'-app'
    $configuredImages=(Invoke-DockerRead @('compose','config','--images','app')) -split '\r?\n'
    if ($defaultTag -notin $configuredImages) { throw 'Could not identify the default local app tag.' }
    & $dockerCommand image tag $candidateImage $defaultTag
    if ($LASTEXITCODE -ne 0 -or (Invoke-DockerRead @('image','inspect','--format','{{.Id}}',$defaultTag)) -ne $candidateImage) {
        throw 'App is running, but its default Compose tag could not be verified.'
    }
    Write-Output ('Verified default Compose tag: ' + $defaultTag)
}
Write-Output ('App deployment checks passed; DB container/volume unchanged. Rollout metadata: ' + $rolloutRoot)
} finally {Exit-RevocationOperation $operation}
