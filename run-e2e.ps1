#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Run Playwright E2E tests against the running Changepreneurship stack.

.DESCRIPTION
    Builds the Playwright container (if needed), runs the tests, and opens the
    HTML report.  All services must be up (docker compose up -d) before running.

.PARAMETER Suite
    Which test suite to run:
        all     — full suite (default)
        smoke   — @smoke tagged tests only (fast, ~2 min)
        visual  — @visual screenshot regression tests

.PARAMETER UpdateSnapshots
    Pass this flag to regenerate visual baselines.

.EXAMPLE
    .\run-e2e.ps1
    .\run-e2e.ps1 -Suite smoke
    .\run-e2e.ps1 -Suite visual -UpdateSnapshots
#>
param(
    [ValidateSet('all', 'smoke', 'visual')]
    [string]$Suite = 'all',
    [switch]$UpdateSnapshots
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$env:RATELIMIT_ENABLED = 'false'

Write-Host "==> Seeding demo users into DB..." -ForegroundColor Cyan
docker exec changepreneurship-backend python3 /app/seed_demo_full.py
if ($LASTEXITCODE -ne 0) {
    Write-Warning "Seed script exited non-zero — continuing (DB may already be up to date)"
}

Write-Host "==> Building Playwright container..." -ForegroundColor Cyan
docker compose --profile e2e build playwright

$cmd = switch ($Suite) {
    'smoke'  { 'npm run test:smoke' }
    'visual' { 'npm run test:visual' }
    default  { 'npm test' }
}

if ($UpdateSnapshots) {
    $cmd = "npx playwright test --update-snapshots"
    if ($Suite -ne 'all') {
        $grep = if ($Suite -eq 'smoke') { '@smoke' } else { '@visual' }
        $cmd = "npx playwright test --grep `"$grep`" --update-snapshots"
    }
}

Write-Host "==> Running: $cmd" -ForegroundColor Cyan
docker compose --profile e2e run --rm playwright sh -c $cmd
$exitCode = $LASTEXITCODE

# Copy report out
$reportSrc = Join-Path $root "playwright\playwright-report"
if (Test-Path $reportSrc) {
    Write-Host "`n==> Report available at: $reportSrc\index.html" -ForegroundColor Green
    if ($exitCode -eq 0) {
        Write-Host "==> ALL TESTS PASSED" -ForegroundColor Green
    } else {
        Write-Host "==> SOME TESTS FAILED — see report above" -ForegroundColor Red
    }
}

exit $exitCode
