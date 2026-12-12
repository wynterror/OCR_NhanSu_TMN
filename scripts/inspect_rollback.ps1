param(
    [Parameter(Mandatory = $true)][string]$RolloutDirectory,
    [switch]$CreateSnapshot,
    [ValidateRange(2,600)][int]$TimeoutSeconds=90,
    [switch]$Worker,
    [string]$ReportPath
)
# Default is Docker read-only. Optional snapshot commits APP only; never builds,
# restarts or edits app/DB records. No raw Config/Env values enter the report.
$ErrorActionPreference = 'Stop'
$workspaceRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $workspaceRoot
if (-not $Worker) {
    $arguments=@((Join-Path $PSScriptRoot 'run_rollback_diagnostic.py'),'--rollout-directory',$RolloutDirectory,'--timeout-seconds',[string]$TimeoutSeconds)
    if ($CreateSnapshot) { throw 'Run read-only diagnostic first; snapshot is not part of CPU investigation.' }
    & (Join-Path $workspaceRoot '.venv\Scripts\python.exe') @arguments
    exit $LASTEXITCODE
}
$diagnosticDestination = [IO.Path]::GetFullPath($ReportPath)
if (-not $diagnosticDestination.StartsWith(((Join-Path $workspaceRoot '.cache')+'\'),[StringComparison]::OrdinalIgnoreCase)) { throw 'Diagnostic report must stay under .cache.' }
$report = [ordered]@{ schema_version=2; production_deployment=$false; production_record_writes=$false; environment_values_omitted=$true }
$diagnosticStage = 'initialize'
$diagnosticClock=[Diagnostics.Stopwatch]::StartNew()
$stageClock=[Diagnostics.Stopwatch]::StartNew()
$timings=New-Object System.Collections.ArrayList
function Set-DiagnosticStage([string]$Stage) {
    [void]$timings.Add([pscustomobject]@{stage=$script:diagnosticStage;elapsed_ms=$script:stageClock.ElapsedMilliseconds})
    $script:diagnosticStage=$Stage
    $script:stageClock.Restart()
    # Persist only safe progress; a malformed final report cannot hide the last
    # completed phase. Supervisor can mark this FAILED even after a CPU hang.
    [ordered]@{status='IN_PROGRESS';stage=$Stage;elapsed_ms=$script:diagnosticClock.ElapsedMilliseconds;timings=@($script:timings.ToArray());environment_values_omitted=$true} |
        ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $script:diagnosticDestination -Encoding UTF8
}
trap {
    # Even a parser/metadata error must leave evidence without printing the
    # ErrorRecord.Message/line text, which could contain raw Config/ENV JSON.
    $report.diagnostic_completed = $false
    $report.error_stage = $diagnosticStage
    $report.error_type = $_.Exception.GetType().Name
    $report.error_line = $_.InvocationInfo.ScriptLineNumber
    $report.status='FAILED'
    $report.stage=$diagnosticStage
    $report.elapsed_ms=$diagnosticClock.ElapsedMilliseconds
    $report.timings=@($timings.ToArray())
    $report | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $diagnosticDestination -Encoding UTF8
    Write-Output ('Diagnostic stopped safely; sanitized report: ' + $diagnosticDestination)
    exit 2
}
. (Join-Path $PSScriptRoot 'rollback_image.ps1')
Set-DiagnosticStage 'docker-command'
$dockerCommand = (Get-Command docker -ErrorAction Stop).Source
Set-DiagnosticStage 'rollout-directory'
$directory = (Resolve-Path -LiteralPath $RolloutDirectory).Path
$privateRoot = (Join-Path $workspaceRoot '.cache') + [IO.Path]::DirectorySeparatorChar
if (-not $directory.StartsWith($privateRoot, [StringComparison]::OrdinalIgnoreCase) -or (Split-Path -Leaf $directory) -notmatch '^rollout-') { throw 'Expected rollout directory under workspace .cache.' }
$tag = 'ocr-quyet-dinh:before-revocation-' + (Split-Path -Leaf $directory).Substring(8)
$logPath = Join-Path $directory 'diagnostic.private.log'
function Read-DockerDiagnostic {
    param([string[]]$DockerArguments, [string]$Stage)
    Set-DiagnosticStage $Stage
    return Invoke-RollbackDocker $dockerCommand $DockerArguments $logPath $Stage
}
function Get-ValueShape {
    param($Value)
    if ($null -eq $Value) { return [pscustomobject]@{kind='null';count=0;keys=@()} }
    if ($Value -is [string]) { return [pscustomobject]@{kind='string';count=$Value.Length;keys=@()} }
    if ($Value -is [array]) { return [pscustomobject]@{kind='array';count=$Value.Count;keys=@()} }
    return [pscustomobject]@{kind=$Value.GetType().Name;count=@($Value.PSObject.Properties).Count;keys=@($Value.PSObject.Properties.Name)}
}
$report.requested_tag = $tag
Set-DiagnosticStage 'engine-context-store'
$context = Read-DockerDiagnostic @('context','show') 'diagnostic-context'
if ($context.ExitCode -eq 0) { $report.context = $context.Text }
$version = Read-DockerDiagnostic @('version','--format','{{.Server.Version}}') 'diagnostic-engine'
if ($version.ExitCode -ne 0) { throw 'Docker Engine unavailable.' }
$report.engine_version = $version.Text
$compose = Read-DockerDiagnostic @('compose','config','-q') 'diagnostic-compose-config'
if ($compose.ExitCode -ne 0) { throw 'Compose configuration invalid.' }
$report.compose_config_validated=$true
$store = Read-DockerDiagnostic @('info','--format','{{json .DriverStatus}}') 'diagnostic-store'
if ($store.ExitCode -eq 0) { $report.image_store = $store.Text | ConvertFrom-Json }
$app = Read-DockerDiagnostic @('compose','ps','-q','app') 'diagnostic-app-id'
if ($app.ExitCode -ne 0 -or $app.Text -notmatch '^[a-f0-9]{64}$') { throw 'Cannot identify exactly one app container.' }
Set-DiagnosticStage 'container-metadata'
$containerResult = Read-DockerDiagnostic @('container','inspect','--format','{{json .}}',$app.Text) 'diagnostic-container'
if ($containerResult.ExitCode -ne 0) { throw 'Cannot inspect running app.' }
$container = $containerResult.Text | ConvertFrom-Json
$report.source_container_id = $container.Id
$report.container_recorded_image_id = $container.Image
$report.container_image_reference = $container.Config.Image
$report.source_running = [bool]$container.State.Running
$report.source_image_inspect = [ordered]@{}
Set-DiagnosticStage 'source-image-metadata'
foreach ($reference in @($container.Image, $container.Config.Image) | Select-Object -Unique) {
    $source = Get-RollbackImage $dockerCommand $reference $logPath 'diagnostic-original-image'
    $report.source_image_inspect[$reference] = [pscustomobject]@{found=($null -ne $source);image_id=$(if($source){$source.Id}else{$null});id_matches_container=($source -and $source.Id -eq $container.Image)}
}
$commitId = $null
Set-DiagnosticStage 'optional-snapshot'
if ($CreateSnapshot) {
    $suffix = 'diagnostic-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,8)
    $snapshotDirectory = Join-Path $privateRoot ('rollout-' + $suffix)
    New-Item -ItemType Directory -Path $snapshotDirectory | Out-Null
    Protect-RolloutDirectory -Path $snapshotDirectory
    $logPath = Join-Path $snapshotDirectory 'diagnostic.private.log'
    $tag = 'ocr-quyet-dinh:before-revocation-' + $suffix
    $created = Read-DockerDiagnostic @('commit','--message','Local OCR diagnostic rollback snapshot','--change',('LABEL ocr.rollback.source-container=' + $container.Id),$container.Id,$tag) 'diagnostic-commit'
    $report.snapshot_requested=$true
    $report.commit_exit_code=$created.ExitCode
    if ($created.ExitCode -eq 0 -and $created.Text -match '^sha256:[a-f0-9]{64}$') { $commitId=$created.Text }
}
$report.rollback_tag=$tag
$report.commit_returned_id=$commitId
$report.commit_returned_id_available=($null -ne $commitId)
Set-DiagnosticStage 'committed-image-metadata'
$image = Get-RollbackImage $dockerCommand $tag $logPath 'diagnostic-committed-image'
$report.image_inspect_passed=($null -ne $image)
if ($image) {
    Set-DiagnosticStage 'committed-image-shapes'
    $report.rollback_image_id=$image.Id
    $report.commit_id_matches_inspect_id=$(if($commitId){$commitId -ceq $image.Id}else{$null})
    $report.repo_tag_matches=(@($image.RepoTags) -contains $tag)
    $report.source_label_matches=($image.Config.Labels.'ocr.rollback.source-container' -ceq $container.Id)
    $report.label_names=@($image.Config.Labels.PSObject.Properties.Name)
    $fields=[ordered]@{}
    foreach ($key in @('Cmd','Entrypoint','WorkingDir','User','ExposedPorts','Volumes','StopSignal','Healthcheck')) {
        Set-DiagnosticStage ('compare-' + $key + '-raw-container')
        $expected=ConvertTo-Json -InputObject $container.Config.$key -Depth 20 -Compress
        Set-DiagnosticStage ('compare-' + $key + '-raw-image')
        $actual=ConvertTo-Json -InputObject $image.Config.$key -Depth 20 -Compress
        Set-DiagnosticStage ('compare-' + $key + '-canonical-container')
        $semanticExpected=ConvertTo-RollbackCanonicalJson $container.Config.$key
        Set-DiagnosticStage ('compare-' + $key + '-canonical-image')
        $semanticActual=ConvertTo-RollbackCanonicalJson $image.Config.$key
        Set-DiagnosticStage ('compare-' + $key + '-shape-container')
        $containerShape=Get-ValueShape $container.Config.$key
        Set-DiagnosticStage ('compare-' + $key + '-shape-image')
        $imageShape=Get-ValueShape $image.Config.$key
        $fields[$key]=[pscustomobject]@{raw_json_equal=($expected -ceq $actual);semantic_json_equal=($semanticExpected -ceq $semanticActual);container_shape=$containerShape;image_shape=$imageShape}
    }
    $report.startup_fields=$fields
    Set-DiagnosticStage 'compare-environment'
    $left=ConvertTo-Json -InputObject @($container.Config.Env | Sort-Object -CaseSensitive) -Compress
    $right=ConvertTo-Json -InputObject @($image.Config.Env | Sort-Object -CaseSensitive) -Compress
    $report.environment_equal=($left -ceq $right)
    $report.environment_counts=@{container=@($container.Config.Env).Count;image=@($image.Config.Env).Count}
    Set-DiagnosticStage 'verify-startup-config'
    $report.legacy_startup_verification_passed=(Test-RollbackStartupConfig $container.Config $image.Config -IncludeEnvironment)
}
$oldLog=Join-Path $directory 'rollback.private.log'
Set-DiagnosticStage 'old-stage-log'
if (Test-Path -LiteralPath $oldLog) {
    # Get-Content decorates each string with PSDrive/PSProvider/PSPath. PS5.1
    # ConvertTo-Json -Depth 20 traverses that extended provider graph, consuming
    # CPU even though the visible log line is tiny. Read bare CLR strings.
    $report.original_stage_exit_codes=@([IO.File]::ReadAllLines($oldLog,[Text.Encoding]::UTF8) | Where-Object { $_ -match '^[a-z-]+ exit=-?\d+$' })
}
$report.diagnostic_completed = $true
Set-DiagnosticStage 'serialize-report'
$report.status='PASS'
$report.rollback_verified=$false # Inspection is not the deployment rollback gate.
$report.stage='completed'
$report.elapsed_ms=$diagnosticClock.ElapsedMilliseconds
$report.timings=@($timings.ToArray())
$report | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $diagnosticDestination -Encoding UTF8
Write-Output ('Sanitized diagnostic report: ' + $diagnosticDestination)
Write-Output 'No deployment was performed. Retain local snapshot images; do not push or export them.'
exit 0
