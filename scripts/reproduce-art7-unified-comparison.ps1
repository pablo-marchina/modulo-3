param(
    [string]$Repo = (Get-Location).Path,
    [switch]$SkipRebuild,
    [switch]$NoDownload,
    [switch]$KeepExistingRaw,
    [switch]$WriteLock
)

$ErrorActionPreference = "Stop"
if (-not (Get-Command pixi -ErrorAction SilentlyContinue)) {
    throw "pixi is required for Artifact 7 reproduction. Install pixi and run this wrapper again."
}

$script = Join-Path $PSScriptRoot "reproduce_art7_unified_comparison.py"
$argsList = @($script, "--repo", $Repo)
if ($SkipRebuild) {
    $argsList += "--skip-rebuild"
} elseif (-not $NoDownload -and -not $KeepExistingRaw) {
    # ANS republishes historical files in place and the downloader skips existing files.
    # A canonical rebuild therefore requests a transactional ANS raw refresh first.
    $argsList += "--refresh-ans-raw"
}
if ($NoDownload) { $argsList += "--no-download" }
if ($WriteLock) { $argsList += "--write-lock" }

& pixi run python @argsList
if ($LASTEXITCODE -ne 0) { throw "Artifact 7 reproduction failed with exit code $LASTEXITCODE" }
