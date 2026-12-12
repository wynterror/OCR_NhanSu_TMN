param([string]$Readiness, [string]$Backup, [ValidateRange(2,600)][int]$DiagnosticTimeoutSeconds=90)
# One operator command. All database writes in acceptance target a newly-created
# synthetic row only. Never removes/restores a production database or volume.
$ErrorActionPreference = 'Stop'
$workspaceRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $workspaceRoot
. (Join-Path $PSScriptRoot 'rollback_image.ps1')
$runId = (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,8)
$runRoot = Join-Path $workspaceRoot ('.cache\complete-deploy-' + $runId)
$publicReport = Join-Path $workspaceRoot ('.cache\deployment-result-' + $runId + '.json')
$summary = [ordered]@{ status='IN_PROGRESS'; stage='initialize'; backup=$Backup; personnel_records_modified=$false; database_or_volume_deleted=$false; synthetic_test_expected=$true }
$python = Join-Path $workspaceRoot '.venv\Scripts\python.exe'
$start = Get-Date
$rollout = $null
$rolloutStarted=$false
$operation=$null
$stageClock=[Diagnostics.Stopwatch]::StartNew()
$stageTimings=New-Object System.Collections.ArrayList
$previousProcessEnvironment = @{}
foreach ($key in @('NODE_PATH','BROWSER_CHANNEL','OCR_SYNTHETIC_REPORT','OCR_LAN_REPORT','OCR_UI_AUDIT_DOC_ID','OCR_UI_AUDIT_REPORT','OCR_EXPECT_WORKFLOW','OCR_EXPECT_EMPLOYEE_ROI')) { $previousProcessEnvironment[$key]=[Environment]::GetEnvironmentVariable($key, 'Process') }
function Save-DeploymentResult {
    $summary.updated_at=(Get-Date).ToUniversalTime().ToString('o')
    $summary.timings=@($stageTimings.ToArray())
    $summary | ConvertTo-Json -Depth 15 | Set-Content -LiteralPath $publicReport -Encoding UTF8
}
function Set-DeploymentStage([string]$Stage) {
    [void]$stageTimings.Add([pscustomobject]@{stage=$summary.stage;elapsed_ms=$stageClock.ElapsedMilliseconds})
    $stageClock.Restart()
    $summary.stage=$Stage
    Save-DeploymentResult
}
Save-DeploymentResult
try {
    Set-DeploymentStage 'initialize-private-run-directory'
    New-Item -ItemType Directory -Path $runRoot -ErrorAction Stop | Out-Null
    Protect-RolloutDirectory -Path $runRoot
    $operation=Enter-RevocationOperation -WorkspaceRoot $workspaceRoot
    Set-DeploymentStage 'docker-preflight'
    $docker = (Get-Command docker -ErrorAction Stop).Source
    if (-not $Readiness) {throw 'A verified READY report is required; prepare readiness first.'}
    Set-DeploymentStage 'readiness-evidence'
    $nativeExit=Invoke-LoggedNativeCommand $python @('scripts/check_readiness.py','--report',$Readiness) (Join-Path $runRoot 'readiness.private.log')
    if ($nativeExit -ne 0) {throw 'Readiness is stale or incomplete; no deployment.'}
    $readyEvidence=Get-Content -LiteralPath $Readiness -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($Backup -and [IO.Path]::GetFullPath($Backup) -ne [IO.Path]::GetFullPath($readyEvidence.backup)) {throw 'Backup differs from READY evidence.'}
    $Backup=$readyEvidence.backup
    $summary.backup=$Backup
    $summary.readiness=$Readiness
    Set-DeploymentStage 'existing-rollback-diagnostic'
    $oldRollout = Get-ChildItem -LiteralPath (Join-Path $workspaceRoot '.cache') -Directory -Filter 'rollout-*' | Where-Object { $_.Name -notlike 'rollout-diagnostic-*' } | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($oldRollout) {
        # Separate supervised process: a CPU hang or `exit` in the inspector
        # cannot bypass this script's catch/finally or leave child CLI orphans.
        $diagnosticPointer=Join-Path $runRoot 'diagnostic-result.private.json'
        $nativeExit=Invoke-LoggedNativeCommand $python @((Join-Path $PSScriptRoot 'run_rollback_diagnostic.py'),'--rollout-directory',$oldRollout.FullName,'--timeout-seconds',[string]$DiagnosticTimeoutSeconds,'--result-file',$diagnosticPointer) (Join-Path $runRoot 'diagnostic.private.log')
        if ($nativeExit -ne 0) { throw 'Read sanitized rollback-diagnostic report before continuing' }
        $diagnosticPath=(Get-Content -LiteralPath $diagnosticPointer -Raw -Encoding UTF8 | ConvertFrom-Json).report
        if (-not ([IO.Path]::GetFullPath($diagnosticPath)).StartsWith(((Join-Path $workspaceRoot '.cache')+'\'),[StringComparison]::OrdinalIgnoreCase)) {throw 'Invalid diagnostic report path'}
        $diagnostic=Get-Content -LiteralPath $diagnosticPath -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($diagnostic.status -ne 'PASS' -or -not $diagnostic.diagnostic_completed -or -not $diagnostic.compose_config_validated) {throw 'Bounded Docker preflight incomplete'}
        $summary.engine_version=$diagnostic.engine_version
        $summary.diagnostic_report=$diagnosticPath
    } else {throw 'Existing rollout metadata required for diagnostic; app unchanged'}
    Set-DeploymentStage 'backup-freshness'
    $nativeExit=Invoke-LoggedNativeCommand $python @('scripts/check_deployment.py','--phase','before','--backup',$Backup) (Join-Path $runRoot 'before.private.log')
    if ($nativeExit -ne 0) {
        throw 'Prepared backup changed; create and verify new readiness before deployment.'
    }
    $summary.backup_verified=$true
    Set-DeploymentStage 'verified-rollback-and-app-rollout'
    $rolloutStarted=$true
    & (Join-Path $PSScriptRoot 'deploy_revocation.ps1') -Backup $Backup -Readiness $Readiness *> (Join-Path $runRoot 'rollout.private.log')
    if ($LASTEXITCODE -ne 0) { throw 'App rollout returned failure' }
    $rollout = Get-ChildItem -LiteralPath (Join-Path $workspaceRoot '.cache') -Directory -Filter 'rollout-*' | Where-Object { $_.CreationTime -ge $start -and (Test-Path -LiteralPath (Join-Path $_.FullName 'before.json')) } | Sort-Object CreationTime -Descending | Select-Object -First 1
    if (-not $rollout) { throw 'Verified rollback metadata missing after rollout' }
    $before = Get-Content -LiteralPath (Join-Path $rollout.FullName 'before.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $summary.rollback_image=$before.rollback_image
    $summary.rollback_image_id=$before.rollback_image_id
    $appId = (& $docker compose ps -q app) -join ''
    $newImage = (& $docker container inspect --format '{{.Image}}' $appId) -join ''
    $dbId = (& $docker compose ps -q db) -join ''
    $dbHealth = (& $docker container inspect --format '{{.State.Health.Status}}' $dbId) -join ''
    if ($appId -eq $before.app_id -or $newImage -eq $before.image -or $dbId -ne $before.db_id -or $dbHealth -ne 'healthy') { throw 'Runtime image/container/DB acceptance failed' }
    $summary.new_app_container=$appId
    $summary.new_app_image=$newImage
    $summary.db_container_unchanged=$true
    $summary.postgresql_healthy=$true
    Set-DeploymentStage 'live-synthetic-api-acceptance'
    $apiReport = Join-Path $workspaceRoot ('.cache\acceptance-api-' + $runId + '.json')
    $nativeExit=Invoke-LoggedNativeCommand $python @('scripts/accept_deployment.py','--backup',$Backup,'--allow-synthetic-record','--report',$apiReport) (Join-Path $runRoot 'acceptance-api.private.log')
    if ($nativeExit -ne 0) { throw 'Synthetic real API acceptance failed' }
    $api = Get-Content -LiteralPath $apiReport -Raw -Encoding UTF8 | ConvertFrom-Json
    $summary.synthetic_document_id=$api.synthetic_document_id
    Set-DeploymentStage 'live-lan-browser-acceptance'
    $node = (Get-Command node -ErrorAction Stop).Source
    $nativeExit=Invoke-LoggedNativeCommand $node @('-e',"require.resolve('playwright')") (Join-Path $runRoot 'playwright.private.log')
    if ($nativeExit -ne 0) {
        $bundledModules = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules'
        if (-not (Test-Path -LiteralPath (Join-Path $bundledModules 'playwright'))) { throw 'Install project Playwright dependency before browser acceptance' }
        $env:NODE_PATH=$bundledModules
    }
    $env:BROWSER_CHANNEL='msedge'
    $env:OCR_SYNTHETIC_REPORT=$apiReport
    $env:OCR_LAN_REPORT=Join-Path $workspaceRoot ('.cache\acceptance-lan-' + $runId + '.json')
    $nativeExit=Invoke-LoggedNativeCommand $node @('scripts/check_workspace_lan.cjs') (Join-Path $runRoot 'lan.private.log')
    if ($nativeExit -ne 0) { throw 'Real LAN UI acceptance failed' }
    $lan = Get-Content -LiteralPath $env:OCR_LAN_REPORT -Raw -Encoding UTF8 | ConvertFrom-Json
    if (-not $lan.passed -or -not $lan.real_ui_synthetic_restore_revoke) { throw 'Real browser lifecycle acceptance incomplete' }
    Set-DeploymentStage 'final-data-excel-runtime-verification'
    $nativeExit=Invoke-LoggedNativeCommand $python @('scripts/check_deployment.py','--phase','after','--backup',$Backup,'--synthetic-id',$api.synthetic_document_id,'--base-url','http://192.168.2.188:8001') (Join-Path $runRoot 'final.private.log')
    if ($nativeExit -ne 0) { throw 'Final data/API/filter/Excel verification failed' }
    $nativeExit=Invoke-LoggedNativeCommand $docker @('compose','logs','--since',$start.ToUniversalTime().ToString('o'),'--no-color','app') (Join-Path $runRoot 'runtime.private.log')
    if ($nativeExit -ne 0) { throw 'Cannot inspect runtime errors' }
    $severe = @(Get-Content -LiteralPath (Join-Path $runRoot 'runtime.private.log') | Select-String '\bERROR\b|\bCRITICAL\b|Traceback')
    if ($severe.Count) { throw 'Severe runtime errors detected; inspect private logs' }
    Set-DeploymentStage 'live-welcome-ocr-xlsx-acceptance'
    $employeeReport = Join-Path $runRoot 'welcome-acceptance.json'
    $nativeExit=Invoke-LoggedNativeCommand $python @('scripts/accept_workspace_employee.py','--backup',$Backup,'--baseline-api-report',$apiReport,'--allow-synthetic-record','--report',$employeeReport) (Join-Path $runRoot 'welcome.private.log')
    if ($nativeExit -ne 0) { throw 'Real welcome OCR/API/Excel acceptance failed' }
    $employee = Get-Content -LiteralPath $employeeReport -Raw -Encoding UTF8 | ConvertFrom-Json
    $summary.employee_acceptance_passed=$employee.passed
    $summary.employee_synthetic_id=$employee.synthetic_document_id
    $summary.employee_acceptance_report=$employeeReport
    Set-DeploymentStage 'live-workflow-assets-state-acceptance'
    $env:OCR_UI_AUDIT_DOC_ID=$employee.synthetic_document_id
    $env:OCR_UI_AUDIT_REPORT=Join-Path $workspaceRoot ('.cache\workflow-ui-acceptance-' + $runId + '.json')
    $env:OCR_EXPECT_WORKFLOW='1'
    $env:OCR_EXPECT_EMPLOYEE_ROI='1'
    $nativeExit=Invoke-LoggedNativeCommand $node @('scripts/audit_workflow_ui.cjs') (Join-Path $runRoot 'workflow-ui.private.log')
    if ($nativeExit -ne 0) { throw 'Live workflow order, typed form or versioned assets failed acceptance' }
    $summary.workflow_ui_acceptance_passed=$true
    $summary.workflow_ui_report=$env:OCR_UI_AUDIT_REPORT
    Set-DeploymentStage 'real-image-classification-private-probe'
    $nativeExit=Invoke-LoggedNativeCommand $python @('scripts/verify_workflow_samples.py','--docker','--label','deployed','--require-employee-roi') (Join-Path $runRoot 'real-images.private.log')
    if ($nativeExit -ne 0) { throw 'Real transfer/welcome sample classification failed; production samples are read-only' }
    $summary.real_image_classification_passed=$true
    Set-DeploymentStage 'final-runtime-errors'
    $nativeExit=Invoke-LoggedNativeCommand $docker @('compose','logs','--since',$start.ToUniversalTime().ToString('o'),'--no-color','app') (Join-Path $runRoot 'runtime-final.private.log')
    if ($nativeExit -ne 0) { throw 'Cannot inspect final runtime errors' }
    if (@(Get-Content -LiteralPath (Join-Path $runRoot 'runtime-final.private.log') | Select-String '\bERROR\b|\bCRITICAL\b|Traceback').Count) { throw 'Severe runtime errors after final acceptance' }
    $summary.status='SUCCESS'
    $summary.stage='completed'
    $summary.api_acceptance_passed=$true
    $summary.real_lan_ui_acceptance_passed=$true
    $summary.excel_sheets=3
    $summary.excel_columns=@(0,7,4)
    $summary.revoked_excluded_from_excel=$true
    $summary.original_documents_preserved=$api.original_documents_preserved
    $summary.original_files_preserved=$api.original_files_preserved
    $summary.synthetic_final_state='revoked'
    $summary.severe_runtime_errors=0
    Save-DeploymentResult

} catch {
    $summary.status='FAILED'
    $summary.failed_stage=$summary.stage
    $summary.error_type=$_.Exception.GetType().Name
    [void]$stageTimings.Add([pscustomobject]@{stage=$summary.stage;elapsed_ms=$stageClock.ElapsedMilliseconds;failed=$true})
    Save-DeploymentResult
    # Never print native logs/ErrorRecord values or reset the DB. Revert app
    # ONLY when a verified image exists, original data is unchanged and there
    # are no lifecycle events (including the synthetic test).
    $candidate=$null
    if ($rolloutStarted) {
        $candidate = Get-ChildItem -LiteralPath (Join-Path $workspaceRoot '.cache') -Directory -Filter 'rollout-*' | Where-Object { $_.CreationTime -ge $start -and (Test-Path -LiteralPath (Join-Path $_.FullName 'before.json')) } | Sort-Object CreationTime -Descending | Select-Object -First 1
    }
    if ($rolloutStarted -and $candidate -and $docker) {
        $nativeExit=Invoke-LoggedNativeCommand $python @('scripts/can_rollback_app.py','--backup',$Backup) (Join-Path $runRoot 'rollback-gate.private.log')
        if ($nativeExit -eq 0) {
            $prior = Get-Content -LiteralPath (Join-Path $candidate.FullName 'before.json') -Raw -Encoding UTF8 | ConvertFrom-Json
            $found = (& $docker image inspect --format '{{.Id}}' $prior.rollback_image) -join ''
            if ($LASTEXITCODE -eq 0 -and $found -eq $prior.rollback_image_id -and $prior.rollback_image -match '^ocr-quyet-dinh:before-revocation-[a-z0-9_.-]+$') {
                $override = Join-Path $runRoot 'rollback.private.yml'
                @('services:','  app:',('    image: "' + $prior.rollback_image + '"')) | Set-Content -LiteralPath $override -Encoding UTF8
                $nativeExit=Invoke-LoggedNativeCommand $docker @('compose','-f','docker-compose.yml','-f',$override,'up','-d','--no-deps','--no-build','--pull','never','app') (Join-Path $runRoot 'rollback.private.log')
                $summary.app_rollback_succeeded=($nativeExit -eq 0)
            }
        } else { $summary.app_rollback_blocked_by_data_guard=$true }
    }
} finally {
    try {Save-DeploymentResult} finally {
        Exit-RevocationOperation $operation
        foreach ($key in $previousProcessEnvironment.Keys) { [Environment]::SetEnvironmentVariable($key, $previousProcessEnvironment[$key], 'Process') }
    }
}
Write-Output ('Deployment result: ' + $summary.status + '; stage=' + $summary.stage)
Write-Output ('Sanitized report: ' + $publicReport)
if ($summary.status -ne 'SUCCESS') { throw 'Deployment did not pass acceptance. Preserve DB/volumes; inspect sanitized report and private logs.' }
