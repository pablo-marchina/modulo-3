param(
    [string]$Repo = (Get-Location).Path,
    [switch]$SkipRebuild,
    [switch]$NoDownload,
    [switch]$WriteLock
)

$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "reproduce_art7_unified_comparison.py"
$argsList = @($script, "--repo", $Repo)
if ($SkipRebuild) { $argsList += "--skip-rebuild" }
if ($NoDownload) { $argsList += "--no-download" }
if ($WriteLock) { $argsList += "--write-lock" }

if (Get-Command pixi -ErrorAction SilentlyContinue) {
    & pixi run python @argsList
} else {
    & python @argsList
}
if ($LASTEXITCODE -ne 0) { throw "Artifact 7 reproduction failed with exit code $LASTEXITCODE" }
