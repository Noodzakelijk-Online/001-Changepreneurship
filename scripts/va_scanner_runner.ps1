# PowerShell launcher for Changepreneurship VA Scanner Engine
param(
    [ValidateSet("self_check", "self_heal", "self_improve")]
    [string]$Mode = "self_check",
    [switch]$Json,
    [switch]$EnsureTools
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path "$PSScriptRoot\.."

if ($EnsureTools -or -not (Test-Path "$root\tools\bin\trivy.exe")) {
    & "$root\scripts\install_scanner_tools.ps1"
}

$py = "$root\changepreneurship-backend\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    $py = "python"
}

$script = "$root\tools\scanner_engine\run_scanners.py"
if ($Json) {
    & $py $script --mode $Mode --json
} else {
    & $py $script --mode $Mode
}
