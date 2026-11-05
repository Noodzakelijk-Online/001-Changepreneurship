# Standalone Scanner Binaries Directory

This directory hosts standalone Windows binaries required for the 22 code scanners and 10 speed profilers:
- `actionlint.exe` (GitHub Actions workflow linter)
- `dive.exe` (Docker image layer explorer)
- `gitleaks.exe` (Secret leak detector)
- `gofumpt.exe` (Go strict formatter)
- `golangci-lint.exe` (Go meta-linter)
- `gosec.exe` (Go security checker)
- `hadolint.exe` (Dockerfile linter)
- `k6.exe` (Load and performance testing)
- `osv-scanner.exe` (Open Source Vulnerability scanner)
- `trivy.exe` (Comprehensive vulnerability & misconfiguration scanner)

### Installation
Run the automated installation script from repo root:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_scanner_tools.ps1
```
Or run the VA scanner runner which automatically verifies dependencies:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\va_scanner_runner.ps1 -Mode self_check
```
