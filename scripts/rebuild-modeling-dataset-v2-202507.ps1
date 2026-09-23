param(
    [string]$Repo = (Get-Location).Path,
    [switch]$NoDownload,
    [switch]$WriteLock
)

$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "rebuild_modeling_dataset_v2_202507.py"
$argsList = @($script, "--repo", $Repo)
if ($NoDownload) { $argsList += "--no-download" }
if ($WriteLock) { $argsList += "--write-lock" }

if (Get-Command pixi -ErrorAction SilentlyContinue) {
    & pixi run python @argsList
} else {
    & python @argsList
}
if ($LASTEXITCODE -ne 0) { throw "Canonical V2 rebuild failed with exit code $LASTEXITCODE" }

$out = Join-Path $Repo "data\interim\modeling_dataset_v2_202507.csv"
if (-not (Test-Path $out)) {
    throw "Canonical CSV was not generated: $out"
}
Write-Host "Generated and validated: $out"
