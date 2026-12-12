param([string]$ResultFile)
# Snapshot/verify only: never rebuilds, migrates, or changes app/DB records.
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
. (Join-Path $PSScriptRoot 'rollback_image.ps1')
$operation=$null
try {
    $operation=Enter-RevocationOperation -WorkspaceRoot $root
    $docker=(Get-Command docker -ErrorAction Stop).Source
    $appId=((& $docker compose ps -q app) -join '').Trim()
    if ($LASTEXITCODE -ne 0 -or $appId -notmatch '^[a-f0-9]{64}$') { throw 'Cannot identify live app.' }
    $suffix='readiness-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'-'+[guid]::NewGuid().ToString('N').Substring(0,8)
    $directory=Join-Path $root ('.cache\rollout-'+$suffix)
    New-Item -ItemType Directory -Path $directory -ErrorAction Stop | Out-Null
    Protect-RolloutDirectory $directory
    $tag='ocr-quyet-dinh:before-revocation-'+$suffix
    $metadata=New-VerifiedRollbackImage -DockerCommand $docker -AppContainerId $appId -RollbackTag $tag -MetadataDirectory $directory
    $result=[ordered]@{rollback_verified=$metadata.verified;rollback_tag=$metadata.tag;rollback_image_id=$metadata.image_id;source_container_id=$metadata.source_container_id;source_runtime_image_id=$metadata.container_image_id;metadata_directory=$directory;production_deployment=$false}
    if ($ResultFile) {
        $path=[IO.Path]::GetFullPath($ResultFile)
        if (-not $path.StartsWith(((Join-Path $root '.cache')+'\'),[StringComparison]::OrdinalIgnoreCase)) {throw 'Result must remain under .cache.'}
        $result | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $path -Encoding UTF8
    }
    $result | ConvertTo-Json -Depth 4
} finally { Exit-RevocationOperation $operation }
