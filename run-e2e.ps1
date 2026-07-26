#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Run Playwright E2E tests against the running Changepreneurship stack.

.DESCRIPTION
    Starts the isolated E2E Compose profile, builds the Playwright container,
    runs the tests, and leaves the report under graphify-out/. The profile has
    its own database and backend; it never seeds the production stack.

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
$previousLocation = Get-Location

# Use a dedicated Compose project so scoped `down --volumes` cleanup can never
# remove resources from the production project in the same checkout.
$previousComposeProject = $env:COMPOSE_PROJECT_NAME

# The E2E Compose backend also pins this value to false. Keep the wrapper
# deterministic for callers that inherit a rate-limit setting in their shell.
$hadPreviousRateLimit = Test-Path Env:RATELIMIT_ENABLED
$previousRateLimit = $env:RATELIMIT_ENABLED

$composeArgs = @('compose', '--profile', 'e2e')
$exitCode = 1
$composeContextReady = $false
$testRunFinished = $false

try {
    Set-Location $root
    $e2eProjectName = ((Split-Path -Leaf $root).ToLowerInvariant() + '-e2e') -replace '[^a-z0-9_-]', '-'
    $env:COMPOSE_PROJECT_NAME = $e2eProjectName
    $env:RATELIMIT_ENABLED = 'false'
    $composeContextReady = $true

    Write-Host "==> Starting isolated E2E services..." -ForegroundColor Cyan
    Write-Host "    Required: E2E_POSTGRES_PASSWORD, E2E_REDIS_PASSWORD, E2E_SECRET_KEY" -ForegroundColor DarkGray
    docker @composeArgs up -d --build frontend-e2e
    if ($LASTEXITCODE -ne 0) {
        throw "Isolated E2E services failed to start"
    }

    Write-Host "==> Building Playwright container..." -ForegroundColor Cyan
    docker @composeArgs build fixture-seed playwright
    if ($LASTEXITCODE -ne 0) {
        throw "E2E fixture or Playwright container build failed"
    }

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
    docker @composeArgs run --rm playwright sh -c $cmd
    $exitCode = $LASTEXITCODE
    $testRunFinished = $true
}
catch {
    Write-Host "==> E2E setup or test run failed: $($_.Exception.Message)" -ForegroundColor Red
    $exitCode = 1
}
finally {
    try {
        if ($composeContextReady) {
            # Cleanup is deliberately in finally so setup/build failures and
            # Ctrl+C do not leave isolated services or mutable E2E volumes.
            Write-Host "==> Stopping isolated E2E services..." -ForegroundColor Cyan
            docker @composeArgs down --volumes --remove-orphans
            if ($LASTEXITCODE -ne 0) {
                Write-Warning "E2E service cleanup failed; inspect docker compose --profile e2e ps."
            }
        }
    }
    finally {
        if ($hadPreviousRateLimit) {
            $env:RATELIMIT_ENABLED = $previousRateLimit
        } else {
            Remove-Item Env:RATELIMIT_ENABLED -ErrorAction SilentlyContinue
        }

        if ($null -eq $previousComposeProject) {
            Remove-Item Env:COMPOSE_PROJECT_NAME -ErrorAction SilentlyContinue
        } else {
            $env:COMPOSE_PROJECT_NAME = $previousComposeProject
        }

        Set-Location -LiteralPath $previousLocation.Path
    }

    # Copy report out
    $reportSrc = Join-Path $root "graphify-out\playwright-report"
    if ($testRunFinished -and (Test-Path $reportSrc)) {
        Write-Host "`n==> Report available at: $reportSrc\index.html" -ForegroundColor Green
        if ($exitCode -eq 0) {
            Write-Host "==> ALL TESTS PASSED" -ForegroundColor Green
        } else {
            Write-Host "==> SOME TESTS FAILED — see report above" -ForegroundColor Red
        }
    }
}

# Cleanup commands intentionally run before this final exit; do not use
# `$LASTEXITCODE` here because Docker cleanup would overwrite Playwright's
# result that CI needs to receive.
exit $exitCode
