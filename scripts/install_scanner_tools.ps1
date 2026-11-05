# Windows setup script: downloads and verifies all standalone scanner binaries into tools/bin/
[CmdletBinding()]
param(
    [string]$TargetDir = "$PSScriptRoot\..\tools\bin"
)

$ErrorActionPreference = "Stop"
$TargetDir = Resolve-Path (New-Item -ItemType Directory -Force -Path $TargetDir)

Write-Host "Ensuring all standalone scanner executables exist in: $TargetDir" -ForegroundColor Cyan

$tools = @(
    @{ Name = "actionlint.exe"; Url = "https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_windows_amd64.zip"; IsZip = $true; BinName = "actionlint.exe" },
    @{ Name = "dive.exe";       Url = "https://github.com/wagoodman/dive/releases/download/v0.13.1/dive_0.13.1_windows_amd64.zip"; IsZip = $true; BinName = "dive.exe" },
    @{ Name = "gitleaks.exe";   Url = "https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_windows_x64.zip"; IsZip = $true; BinName = "gitleaks.exe" },
    @{ Name = "gofumpt.exe";    Url = "https://github.com/mvdan/gofumpt/releases/download/v0.12.0/gofumpt_v0.12.0_windows_amd64.zip"; IsZip = $true; BinName = "gofumpt.exe" },
    @{ Name = "golangci-lint.exe"; Url = "https://github.com/golangci/golangci-lint/releases/download/v2.15.0/golangci-lint-2.15.0-windows-amd64.zip"; IsZip = $true; SubFolder = "golangci-lint-2.15.0-windows-amd64"; BinName = "golangci-lint.exe" },
    @{ Name = "gosec.exe";      Url = "https://github.com/securego/gosec/releases/download/v2.30.0/gosec_2.30.0_windows_amd64.zip"; IsZip = $true; BinName = "gosec.exe" },
    @{ Name = "hadolint.exe";   Url = "https://github.com/hadolint/hadolint/releases/download/v2.15.1/hadolint-Windows-x86_64.exe"; IsZip = $false; BinName = "hadolint.exe" },
    @{ Name = "k6.exe";         Url = "https://github.com/grafana/k6/releases/download/v2.3.0/k6-v2.3.0-windows-amd64.zip"; IsZip = $true; SubFolder = "k6-v2.3.0-windows-amd64"; BinName = "k6.exe" },
    @{ Name = "osv-scanner.exe";Url = "https://github.com/google/osv-scanner/releases/download/v2.7.0/osv-scanner_windows_amd64.exe"; IsZip = $false; BinName = "osv-scanner.exe" },
    @{ Name = "trivy.exe";      Url = "https://github.com/aquasecurity/trivy/releases/download/v0.76.1/trivy_0.76.1_windows-64bit.zip"; IsZip = $true; BinName = "trivy.exe" }
)

foreach ($t in $tools) {
    $dest = Join-Path $TargetDir $t.Name
    if (Test-Path $dest) {
        Write-Host " [OK] $($t.Name) already present." -ForegroundColor Green
        continue
    }

    Write-Host " Downloading $($t.Name)..." -ForegroundColor Yellow
    $tempFile = [System.IO.Path]::GetTempFileName()
    try {
        Invoke-WebRequest -Uri $t.Url -OutFile $tempFile -UseBasicParsing
        if ($t.IsZip) {
            $extractDir = Join-Path ([System.IO.Path]::GetTempPath()) ([System.Guid]::NewGuid().ToString())
            Expand-Archive -Path $tempFile -DestinationPath $extractDir -Force
            if ($t.SubFolder) {
                $sourceBin = Join-Path (Join-Path $extractDir $t.SubFolder) $t.BinName
            } else {
                $sourceBin = Join-Path $extractDir $t.BinName
            }
            if (-not (Test-Path $sourceBin)) {
                $found = Get-ChildItem -Path $extractDir -Filter $t.BinName -Recurse | Select-Object -First 1
                if ($found) { $sourceBin = $found.FullName }
            }
            Copy-Item -Path $sourceBin -Destination $dest -Force
            Remove-Item -Path $extractDir -Recurse -Force
        } else {
            Copy-Item -Path $tempFile -Destination $dest -Force
        }
        Write-Host " [INSTALLED] $($t.Name)" -ForegroundColor Green
    } finally {
        if (Test-Path $tempFile) { Remove-Item $tempFile -Force }
    }
}

Write-Host "All standalone scanner binaries ready!" -ForegroundColor Cyan
