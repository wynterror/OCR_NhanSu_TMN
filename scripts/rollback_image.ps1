# PowerShell 5.1. Dot-source only: no Docker action runs until called.
function Enter-RevocationOperation {
    param([Parameter(Mandatory=$true)][string]$WorkspaceRoot)
    $path=[IO.Path]::GetFullPath((Join-Path $WorkspaceRoot '.cache\revocation-operation.lock'))
    if (-not (Get-Variable OCRRevocationLocks -Scope Global -ErrorAction SilentlyContinue)) { $global:OCRRevocationLocks=@{} }
    $thread=[Threading.Thread]::CurrentThread.ManagedThreadId
    if ($global:OCRRevocationLocks.ContainsKey($path)) {
        $state=$global:OCRRevocationLocks[$path]
        if ($state.Thread -ne $thread -or $state.Stream.SafeFileHandle.IsClosed) { throw 'Revocation operation already active.' }
        $state.References++
        return $state
    }
    # FileShare.None covers other PowerShell processes/Windows sessions. Nested
    # complete -> deploy calls on this same thread reuse the actual open handle.
    try { $stream=[IO.File]::Open($path,[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None) }
    catch { throw 'Another revocation preparation/deployment holds the operation lock; stop.' }
    $state=[pscustomobject]@{Path=$path;Thread=$thread;Stream=$stream;References=1}
    $global:OCRRevocationLocks[$path]=$state
    return $state
}

function Exit-RevocationOperation {
    param($Lock)
    if ($null -eq $Lock) { return }
    $Lock.References--
    if ($Lock.References -eq 0) {
        $Lock.Stream.Dispose()
        $global:OCRRevocationLocks.Remove($Lock.Path)
    }
}

function Invoke-LoggedNativeCommand {
    param([string]$CommandPath,[string[]]$Arguments,[string]$LogPath)
    # PS5.1 wraps native stderr (including successful Compose progress) as
    # ErrorRecords. Inspect the REAL exit code; preserve private stderr logs.
    $previousPreference=$ErrorActionPreference
    $exitCode=-1
    try {
        $ErrorActionPreference='Continue'
        & $CommandPath @Arguments *> $LogPath
        $exitCode=$LASTEXITCODE
    } catch {
        Add-Content -LiteralPath $LogPath -Value ('native_invocation_failed type='+$_.Exception.GetType().Name) -Encoding UTF8
    } finally {$ErrorActionPreference=$previousPreference}
    return $exitCode
}

function Protect-RolloutDirectory {
    param([Parameter(Mandatory = $true)][string]$Path)
    # Metadata may describe runtime configuration. Image access itself is
    # governed by the existing local Docker daemon permissions, not this ACL.
    $acl = New-Object System.Security.AccessControl.DirectorySecurity
    $acl.SetAccessRuleProtection($true, $false)
    $identity = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
    $principals = @($identity, (New-Object System.Security.Principal.SecurityIdentifier 'S-1-5-18'), (New-Object System.Security.Principal.SecurityIdentifier 'S-1-5-32-544'))
    foreach ($principal in $principals) {
        $rule = New-Object System.Security.AccessControl.FileSystemAccessRule($principal, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
        $acl.AddAccessRule($rule)
    }
    Set-Acl -LiteralPath $Path -AclObject $acl -ErrorAction Stop
}

function Invoke-RollbackDocker {
    param([string]$DockerCommand, [string[]]$DockerArguments, [string]$LogPath, [string]$Stage)
    $previousPreference = $ErrorActionPreference
    $code = -1
    $output = @()
    $clock=[Diagnostics.Stopwatch]::StartNew()
    Add-Content -LiteralPath $LogPath -Value ('timing stage=' + $Stage + ' event=start utc=' + (Get-Date).ToUniversalTime().ToString('o')) -Encoding UTF8
    try {
        # Expected inspect/tag failures must be handled as exit codes on PS5.1,
        # where native stderr can otherwise become a terminating ErrorRecord.
        $ErrorActionPreference = 'Continue'
        $output = @(& $DockerCommand @DockerArguments 2>&1)
        $code = $LASTEXITCODE
    } catch {
        $code = -1
    } finally {
        $ErrorActionPreference = $previousPreference
    }
    # Never log inspect output: Config.Env can contain database credentials.
    Add-Content -LiteralPath $LogPath -Value ($Stage + ' exit=' + $code) -Encoding UTF8
    Add-Content -LiteralPath $LogPath -Value ('timing stage=' + $Stage + ' elapsed_ms=' + $clock.ElapsedMilliseconds) -Encoding UTF8
    return [pscustomobject]@{ ExitCode = $code; Text = (($output | ForEach-Object { $_.ToString() }) -join "`n").Trim() }
}

function ConvertTo-RollbackCanonicalJson {
    param($Value, [int]$Depth=0, $Budget=$null)
    # Compare JSON data, not PowerShell 5.1's serialization order or extra
    # adapted properties on arrays. Preserve scalar types, null vs empty and
    # array order; only JSON object member ordering is insignificant.
    if ($null -eq $Budget) { $Budget=@{nodes=0;clock=[Diagnostics.Stopwatch]::StartNew()} }
    $Budget.nodes++
    if ($Depth -gt 32 -or $Budget.nodes -gt 4096 -or $Budget.clock.ElapsedMilliseconds -gt 2000) {
        throw 'Rollback JSON traversal budget exceeded; verification stopped.'
    }
    if ($null -eq $Value) { return 'null' }
    if ($Value -is [string]) {
        # Copy the CLR string so extended ETS properties (e.g. Get-Content's
        # PSDrive/PSProvider graph) never reach the PS5.1 JSON serializer.
        return (ConvertTo-Json -InputObject ([string]::new($Value.ToCharArray())) -Compress)
    }
    if ($Value -is [bool] -or $Value -is [byte] -or $Value -is [int16] -or $Value -is [int32] -or $Value -is [int64] -or $Value -is [double] -or $Value -is [single] -or $Value -is [decimal]) {
        return (ConvertTo-Json -InputObject $Value -Compress)
    }
    if ($Value -is [System.Collections.IDictionary]) {
        $parts = New-Object 'System.Collections.Generic.List[string]'
        foreach ($key in @($Value.Keys | Sort-Object -CaseSensitive)) {
            $parts.Add(((ConvertTo-RollbackCanonicalJson ([string]$key) ($Depth+1) $Budget) + ':' + (ConvertTo-RollbackCanonicalJson $Value[$key] ($Depth+1) $Budget)))
        }
        return ('{' + ($parts -join ',') + '}')
    }
    if ($Value -is [System.Collections.IList]) {
        $parts = New-Object 'System.Collections.Generic.List[string]'
        foreach ($item in $Value) { $parts.Add((ConvertTo-RollbackCanonicalJson $item ($Depth+1) $Budget)) }
        return ('[' + ($parts -join ',') + ']')
    }
    if ($Value -isnot [pscustomobject]) { throw 'Unsupported rollback JSON object type; verification stopped.' }
    $parts = New-Object 'System.Collections.Generic.List[string]'
    foreach ($property in @($Value.PSObject.Properties | Sort-Object Name -CaseSensitive)) {
        if ($property.MemberType -ne 'NoteProperty') { throw 'Unsupported rollback JSON member; verification stopped.' }
        $parts.Add(((ConvertTo-RollbackCanonicalJson ([string]$property.Name) ($Depth+1) $Budget) + ':' + (ConvertTo-RollbackCanonicalJson $property.Value ($Depth+1) $Budget)))
    }
    return ('{' + ($parts -join ',') + '}')
}

function Test-RollbackStartupConfig {
    param($Expected, $Actual, [switch]$IncludeEnvironment)
    foreach ($key in @('Cmd', 'Entrypoint', 'WorkingDir', 'User', 'ExposedPorts', 'Volumes', 'StopSignal', 'Healthcheck')) {
        $left = ConvertTo-RollbackCanonicalJson $Expected.$key
        $right = ConvertTo-RollbackCanonicalJson $Actual.$key
        if ($left -cne $right) { return $false }
    }
    if ($IncludeEnvironment) {
        $left = ConvertTo-RollbackCanonicalJson @($Expected.Env | Sort-Object -CaseSensitive)
        $right = ConvertTo-RollbackCanonicalJson @($Actual.Env | Sort-Object -CaseSensitive)
        if ($left -cne $right) { return $false }
    }
    return $true
}

function Get-RollbackImage {
    param([string]$DockerCommand, [string]$Reference, [string]$LogPath, [string]$Stage)
    $result = Invoke-RollbackDocker $DockerCommand @('image', 'inspect', '--format', '{{json .}}', $Reference) $LogPath $Stage
    if ($result.ExitCode -ne 0) { return $null }
    try {
        $image = $result.Text | ConvertFrom-Json -ErrorAction Stop
        if ($image.Id -notmatch '^sha256:[a-f0-9]{64}$' -or $image.Os -ne 'linux') { return $null }
        return $image
    } catch { return $null }
}

function Get-RollbackCommitVerification {
    param($Container, $Image, [string]$CommittedId, [string]$Tag)
    $imageFound = $null -ne $Image
    $idMatches = $imageFound -and ($Image.Id -ceq $CommittedId)
    $labelMatches = $imageFound -and ($Image.Config.Labels.'ocr.rollback.source-container' -ceq $Container.Id)
    $differentFields = @()
    $representationOnlyFields = @()
    if ($imageFound) {
        foreach ($key in @('Cmd', 'Entrypoint', 'WorkingDir', 'User', 'ExposedPorts', 'Volumes', 'StopSignal', 'Healthcheck')) {
            $rawLeft = ConvertTo-Json -InputObject $Container.Config.$key -Depth 20 -Compress
            $rawRight = ConvertTo-Json -InputObject $Image.Config.$key -Depth 20 -Compress
            $left = ConvertTo-RollbackCanonicalJson $Container.Config.$key
            $right = ConvertTo-RollbackCanonicalJson $Image.Config.$key
            if ($left -cne $right) { $differentFields += $key }
            elseif ($rawLeft -cne $rawRight) { $representationOnlyFields += $key }
        }
    }
    $startupMatches = $imageFound -and (Test-RollbackStartupConfig $Container.Config $Image.Config -IncludeEnvironment)
    $envMatches = $false
    if ($imageFound) {
        $left = ConvertTo-RollbackCanonicalJson @($Container.Config.Env | Sort-Object -CaseSensitive)
        $right = ConvertTo-RollbackCanonicalJson @($Image.Config.Env | Sort-Object -CaseSensitive)
        $envMatches = $left -ceq $right
    }
    # Safe diagnostics only: no raw Config, command values, labels or ENV values.
    return [pscustomobject]@{
        passed = ($imageFound -and $idMatches -and $labelMatches -and $startupMatches)
        rollback_tag = $Tag; source_container_id = $Container.Id
        original_container_image_id = $Container.Image; commit_returned_id = $CommittedId
        inspected_image_id = $(if ($imageFound) { $Image.Id } else { $null })
        image_inspect_passed = $imageFound; image_id_matches_commit_output = $idMatches
        source_container_label_matches = $labelMatches; startup_and_environment_match = $startupMatches
        different_startup_fields = @($differentFields); environment_matches = $envMatches
        representation_only_startup_fields = @($representationOnlyFields)
        environment_values_omitted = $true; production_deployment = $false
    }
}

function Test-RollbackEffectiveContainer {
    param([string]$DockerCommand, $SourceContainer, $Image, [string]$CommittedId, [string]$Tag, [string]$LogPath)
    # Ask the real daemon to resolve image/runtime defaults. The probe is NEVER
    # started, has no network or host mounts, and is retained for audit. This
    # validates effective settings instead of assuming null/empty equivalence.
    $name = 'ocr-rollback-probe-' + [guid]::NewGuid().ToString('N')
    $created = Invoke-RollbackDocker $DockerCommand @('create','--name',$name,'--network','none','--read-only',
        '--label',('com.docker.compose.project=' + $name),'--label','com.docker.compose.service=effective-config-probe',
        '--label',('ocr.rollback.probe-for=' + $SourceContainer.Id),$Tag) $LogPath 'create-effective-config-probe'
    $proof = [pscustomobject]@{ passed=$false; probe_name=$name; probe_id=$null; probe_never_started=$true; tag_stable=$false; commit_identity_linked=$false; effective_startup_matches=$false }
    if ($created.ExitCode -ne 0 -or $created.Text -notmatch '^[a-f0-9]{64}$') { return $proof }
    $proof.probe_id=$created.Text
    $inspected = Invoke-RollbackDocker $DockerCommand @('container','inspect','--format','{{json .}}',$created.Text) $LogPath 'inspect-effective-config-probe'
    if ($inspected.ExitCode -ne 0) { return $proof }
    try { $probe=$inspected.Text | ConvertFrom-Json -ErrorAction Stop } catch { return $proof }
    if ($probe.Id -ne $created.Text -or $probe.State.Running -or $probe.State.Status -ne 'created' -or $probe.Config.Image -cne $Tag) { return $proof }
    $current = Get-RollbackImage $DockerCommand $Tag $LogPath 'recheck-tag-after-probe'
    $proof.tag_stable=($current -and $current.Id -ceq $Image.Id)
    # Store ID and runtime config ID can be distinct namespaces. Accept only
    # an exact link witnessed by Docker, never an unverified similar reference.
    $proof.commit_identity_linked=($Image.Id -ceq $CommittedId -or $probe.Image -ceq $CommittedId)
    $proof.effective_startup_matches=(Test-RollbackStartupConfig $SourceContainer.Config $probe.Config -IncludeEnvironment)
    $proof.passed=($proof.tag_stable -and $proof.commit_identity_linked -and $proof.effective_startup_matches -and $probe.Config.Labels.'ocr.rollback.source-container' -ceq $SourceContainer.Id)
    return $proof
}

function New-VerifiedRollbackImage {
    param(
        [Parameter(Mandatory = $true)][string]$DockerCommand,
        [Parameter(Mandatory = $true)][string]$AppContainerId,
        [Parameter(Mandatory = $true)][string]$RollbackTag,
        [Parameter(Mandatory = $true)][string]$MetadataDirectory
    )
    if ($AppContainerId -notmatch '^[a-f0-9]{64}$' -or $RollbackTag -notmatch '^ocr-quyet-dinh:before-revocation-[a-z0-9][a-z0-9_.-]*$') {
        throw 'Invalid local rollback container/tag; app unchanged.'
    }
    $log = Join-Path $MetadataDirectory 'rollback.private.log'
    $result = Invoke-RollbackDocker $DockerCommand @('container', 'inspect', '--format', '{{json .}}', $AppContainerId) $log 'source-container'
    if ($result.ExitCode -ne 0) { throw 'Cannot inspect source app container; app unchanged.' }
    $container = $result.Text | ConvertFrom-Json -ErrorAction Stop
    if ($container.Id -ne $AppContainerId -or -not $container.State.Running -or $container.State.Paused -or $container.Image -notmatch '^sha256:[a-f0-9]{64}$') {
        throw 'Source app container is not running as expected; app unchanged.'
    }
    if ($null -ne (Get-RollbackImage $DockerCommand $RollbackTag $log 'check-unused-tag')) {
        throw 'Rollback tag already exists; refusing to overwrite it.'
    }
    $verified = $null
    $method = $null
    $sourceReference = $null
    $candidates = @($container.Image, $container.Config.Image) | Where-Object { $_ } | Select-Object -Unique
    foreach ($candidate in $candidates) {
        $image = Get-RollbackImage $DockerCommand $candidate $log 'inspect-source-image'
        # A reference/tag can move. A successful inspect alone is insufficient.
        if ($null -eq $image -or $image.Id -ne $container.Image -or -not (Test-RollbackStartupConfig $container.Config $image.Config)) { continue }
        $tagged = Invoke-RollbackDocker $DockerCommand @('image', 'tag', $candidate, $RollbackTag) $log 'tag-source-image'
        if ($tagged.ExitCode -ne 0) { continue }
        $tagImage = Get-RollbackImage $DockerCommand $RollbackTag $log 'verify-tagged-image'
        if ($null -ne $tagImage -and $tagImage.Id -eq $container.Image -and (Test-RollbackStartupConfig $container.Config $tagImage.Config)) {
            $verified = $tagImage
            $method = 'tag'
            $sourceReference = $candidate
            break
        }
    }
    if ($null -eq $verified) {
        # Recheck the exact container, not the mutable Compose name/reference.
        $freshResult = Invoke-RollbackDocker $DockerCommand @('container', 'inspect', '--format', '{{json .}}', $AppContainerId) $log 'recheck-before-commit'
        if ($freshResult.ExitCode -ne 0) { throw 'Cannot recheck app before commit; app unchanged.' }
        $fresh = $freshResult.Text | ConvertFrom-Json -ErrorAction Stop
        if ($fresh.Id -ne $AppContainerId -or $fresh.Image -ne $container.Image -or -not $fresh.State.Running -or $fresh.State.Paused -or -not (Test-RollbackStartupConfig $container.Config $fresh.Config -IncludeEnvironment)) {
            throw 'App changed before rollback snapshot; refusing deployment.'
        }
        # Default Docker commit pauses the app briefly for consistency. Mounted
        # storage/DB data are NOT part of this image and retain separate backups.
        $committed = Invoke-RollbackDocker $DockerCommand @('commit', '--message', 'Local OCR pre-revocation rollback', '--change', ('LABEL ocr.rollback.source-container=' + $AppContainerId), $AppContainerId, $RollbackTag) $log 'commit-source-container'
        if ($committed.ExitCode -ne 0 -or $committed.Text -notmatch '^sha256:[a-f0-9]{64}$') {
            throw 'Cannot create rollback image from running app; deployment stopped before rebuild.'
        }
        $commitImage = Get-RollbackImage $DockerCommand $RollbackTag $log 'verify-committed-image'
        $verification = Get-RollbackCommitVerification $container $commitImage $committed.Text $RollbackTag
        if (-not $verification.passed -and $verification.image_inspect_passed -and $verification.source_container_label_matches) {
            $effective = Test-RollbackEffectiveContainer $DockerCommand $container $commitImage $committed.Text $RollbackTag $log
            $verification | Add-Member -NotePropertyName effective_container_proof -NotePropertyValue $effective
            if ($effective.passed) { $verification.passed=$true }
        }
        $verification | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $MetadataDirectory 'rollback-verification.private.json') -Encoding UTF8
        # Sanitized evidence remains readable from the workspace even when the
        # private rollout ACL intentionally excludes the agent sandbox identity.
        $safeReport = Join-Path (Split-Path -Parent $MetadataDirectory) ('rollback-diagnostic-verification-' + [guid]::NewGuid().ToString('N') + '.json')
        $verification | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $safeReport -Encoding UTF8
        if (-not $verification.passed) {
            throw 'Committed rollback image/configuration could not be verified; deployment stopped before rebuild. Inspect rollback-verification.private.json for failed predicates (no ENV values).'
        }
        $verified = $commitImage
        $method = 'commit'
        $sourceReference = $AppContainerId
    }
    $metadata = [pscustomobject]@{
        verified = $true; method = $method; tag = $RollbackTag; image_id = $verified.Id
        source_container_id = $AppContainerId; container_image_id = $container.Image
        container_image_reference = $container.Config.Image; source_reference = $sourceReference
        created_at = (Get-Date).ToUniversalTime().ToString('o'); os = $verified.Os; architecture = $verified.Architecture
        image_created_at = $verified.Created; image_size = $verified.Size
        startup = [pscustomobject]@{ cmd = $verified.Config.Cmd; entrypoint = $verified.Config.Entrypoint; working_dir = $verified.Config.WorkingDir; user = $verified.Config.User; exposed_ports = $verified.Config.ExposedPorts; volumes = $verified.Config.Volumes; stop_signal = $verified.Config.StopSignal; healthcheck = $verified.Config.Healthcheck }
        environment_values_omitted = $true; local_only = $true; mounted_data_included = $false
        environment_preserved_by_commit = ($method -eq 'commit')
    }
    $metadata | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath (Join-Path $MetadataDirectory 'rollback-image.private.json') -Encoding UTF8
    return $metadata
}
