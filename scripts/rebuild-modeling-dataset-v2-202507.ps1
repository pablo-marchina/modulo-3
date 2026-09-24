param(
    [string]$Repo = (Get-Location).Path,
    [switch]$NoDownload,
    [switch]$KeepExistingRaw,
    [switch]$WriteLock
)

$ErrorActionPreference = "Stop"
if (-not (Get-Command pixi -ErrorAction SilentlyContinue)) {
    throw "pixi is required for the canonical V2 rebuild. Install pixi and run this wrapper again."
}

$script = Join-Path $PSScriptRoot "rebuild_modeling_dataset_v2_202507.py"
$argsList = @($script, "--repo", $Repo)
if ($NoDownload) {
    $argsList += "--no-download"
} elseif (-not $KeepExistingRaw) {
    $argsList += "--refresh-ans-raw"
}
if ($WriteLock) { $argsList += "--write-lock" }

& pixi run python @argsList
if ($LASTEXITCODE -ne 0) { throw "Canonical V2 rebuild failed with exit code $LASTEXITCODE" }

$out = Join-Path $Repo "data\interim\modeling_dataset_v2_202507.csv"
if (-not (Test-Path $out)) {
    throw "Canonical CSV was not generated: $out"
}
Write-Host "Generated and validated: $out"
