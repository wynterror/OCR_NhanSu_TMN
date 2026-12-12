[CmdletBinding(PositionalBinding = $false)]
param(
    [string]$StateDirectory,
    [Parameter(Position = 0, ValueFromRemainingArguments = $true)]
    [string[]]$CodexArgs
)

$ErrorActionPreference = 'Stop'
# Use the existing user's Codex state. Do not relocate auth/history into the repo
# or change the Windows profile or persistent environment configuration.
if (-not $StateDirectory) {
    $StateDirectory = [Environment]::GetEnvironmentVariable('CODEX_HOME', 'Process')
}
if (-not $StateDirectory) {
    $profileDirectory = [Environment]::GetEnvironmentVariable('USERPROFILE', 'Process')
    if (-not $profileDirectory) { throw 'USERPROFILE is missing. Supply -StateDirectory with an existing Codex state directory.' }
    $StateDirectory = Join-Path $profileDirectory '.codex'
}
$resolvedStateDirectory = (Resolve-Path -LiteralPath $StateDirectory -ErrorAction Stop).Path
if (-not (Test-Path -LiteralPath $resolvedStateDirectory -PathType Container)) {
    throw 'The Codex state directory must already exist.'
}
$launcher = (Get-Command codex.ps1 -ErrorAction Stop).Source
$previousStateDirectory = [Environment]::GetEnvironmentVariable('CODEX_HOME', 'Process')
$commandExitCode = 1
try {
    [Environment]::SetEnvironmentVariable('CODEX_HOME', $resolvedStateDirectory, 'Process')
    & $launcher @CodexArgs
    $commandExitCode = $LASTEXITCODE
} finally {
    [Environment]::SetEnvironmentVariable('CODEX_HOME', $previousStateDirectory, 'Process')
}
exit $commandExitCode
