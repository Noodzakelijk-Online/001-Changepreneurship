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
        phase116 — focused Phase 116 browser acceptance tests
        compat  — focused Chromium, Firefox, and WebKit compatibility smoke
        ci      — @smoke, @phase116, @queue, @critical, @first-value and @compat in one isolated stack
        visual  — @visual screenshot regression tests

.PARAMETER UpdateSnapshots
    Pass this flag to regenerate visual baselines.

.EXAMPLE
    .\run-e2e.ps1
    .\run-e2e.ps1 -Suite smoke
    .\run-e2e.ps1 -Suite visual -UpdateSnapshots
#>
param(
    [ValidateSet('all', 'smoke', 'phase116', 'compat', 'ci', 'visual')]
    [string]$Suite = 'all',
    [switch]$UpdateSnapshots
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$previousLocation = Get-Location

# Use a dedicated Compose project so scoped `down --volumes` cleanup can never
# remove resources from the production project in the same checkout.
$previousComposeProject = $env:COMPOSE_PROJECT_NAME

# Prevent Compose from implicitly loading the repository's .env file. Preserve
# the caller's setting so the wrapper remains side-effect-free after cleanup.
$hadPreviousComposeDisableEnvFile = Test-Path Env:COMPOSE_DISABLE_ENV_FILE
$previousComposeDisableEnvFile = $env:COMPOSE_DISABLE_ENV_FILE

# The E2E Compose backend also pins this value to false. Keep the wrapper
# deterministic for callers that inherit a rate-limit setting in their shell.
$hadPreviousRateLimit = Test-Path Env:RATELIMIT_ENABLED
$previousRateLimit = $env:RATELIMIT_ENABLED

# Compose interpolates the complete base file even when only the E2E profile is
# selected. Supply disposable process-only values so this wrapper never loads
# repository dotenv data and does not require production credentials.
$e2eEncryptionKeyBytes = [byte[]]::new(32)
[System.Security.Cryptography.RandomNumberGenerator]::Fill($e2eEncryptionKeyBytes)
$e2eEncryptionKey = [Convert]::ToBase64String($e2eEncryptionKeyBytes)
$composeEnvironmentDefaults = [ordered]@{
    POSTGRES_PASSWORD = 'e2e-unused-production-postgres-password'
    REDIS_PASSWORD = 'e2e-unused-production-redis-password'
    SECRET_KEY = 'e2e-unused-production-secret-key-not-for-production-000000000000'
    ENCRYPTION_KEY = $e2eEncryptionKey
    CADDY_ADMIN_HASH = 'e2e-unused-production-caddy-hash'
    E2E_POSTGRES_PASSWORD = 'e2e-postgres-password'
    E2E_REDIS_PASSWORD = 'e2e-redis-password'
    E2E_SECRET_KEY = 'e2e-secret-key-not-for-production-000000000000000000000000'
    E2E_ENCRYPTION_KEY = $e2eEncryptionKey
    E2E_SANDBOX_WEBHOOK_SECRET = 'e2e-sandbox-webhook-secret-not-for-production'
}
$previousComposeEnvironment = @{}
foreach ($name in $composeEnvironmentDefaults.Keys) {
    $previousComposeEnvironment[$name] = @{
        Exists = Test-Path -LiteralPath "Env:$name"
        Value = [Environment]::GetEnvironmentVariable($name, 'Process')
    }
}

$composeFile = Join-Path $root 'docker-compose.yml'
$composeArgs = @('compose', '-f', $composeFile, '--profile', 'e2e')
$exitCode = 1
$composeContextReady = $false
$testRunFinished = $false

try {
    Set-Location $root
    $runId = [Guid]::NewGuid().ToString('N')
    $e2eProjectName = ((Split-Path -Leaf $root).ToLowerInvariant() + "-e2e-$runId") -replace '[^a-z0-9_-]', '-'
    $env:COMPOSE_PROJECT_NAME = $e2eProjectName
    $env:COMPOSE_DISABLE_ENV_FILE = 'true'
    $env:RATELIMIT_ENABLED = 'false'
    foreach ($name in $composeEnvironmentDefaults.Keys) {
        Set-Item -LiteralPath "Env:$name" -Value $composeEnvironmentDefaults[$name]
    }
    $composeContextReady = $true

    Write-Host "==> Starting isolated E2E services..." -ForegroundColor Cyan
    Write-Host "    Using isolated process-scoped E2E credentials; repository dotenv loading is disabled." -ForegroundColor DarkGray
    docker @composeArgs up -d --build frontend-e2e
    if ($LASTEXITCODE -ne 0) {
        throw "Isolated E2E services failed to start"
    }

    Write-Host "==> Building Playwright container..." -ForegroundColor Cyan
    docker @composeArgs build fixture-seed action-worker-e2e playwright
    if ($LASTEXITCODE -ne 0) {
        throw "E2E fixture or Playwright container build failed"
    }

    # The image removes its global npm/npx toolchain after the locked install.
    # Invoke the project-local Playwright CLI directly for every suite.
    $playwrightCli = 'node node_modules/@playwright/test/cli.js'
    $cmd = switch ($Suite) {
        'smoke'  { "$playwrightCli test --grep @smoke" }
        'phase116' { "$playwrightCli test --grep @phase116" }
        'compat' { "$playwrightCli test --config=compat.config.js" }
        'ci' {
            "$playwrightCli test --grep `"@smoke|@phase116|@queue|@critical|@first-value`" && " +
            "$playwrightCli test --config=compat.config.js"
        }
        'visual' { "$playwrightCli test --grep @visual" }
        default  { "$playwrightCli test" }
    }

    if ($UpdateSnapshots) {
        $cmd = "$playwrightCli test --update-snapshots"
        if ($Suite -eq 'compat') {
            $cmd = "$playwrightCli test --config=compat.config.js --update-snapshots"
        } elseif ($Suite -ne 'all') {
            $grep = switch ($Suite) {
                'smoke' { '@smoke' }
                'phase116' { '@phase116' }
                'ci' { '@smoke|@phase116|@queue|@critical|@first-value' }
                default { '@visual' }
            }
            $cmd = "$playwrightCli test --grep `"$grep`" --update-snapshots"
        }
    }

    $playwrightRunArgs = @('run', '--rm')
    if ($UpdateSnapshots) {
        # Keep the test tree read-only during normal/CI runs. An explicit
        # baseline refresh overlays only Playwright's visual snapshot folder.
        $snapshotSource = (
            Resolve-Path -LiteralPath (
                Join-Path $root 'playwright\tests\visual.spec.js-snapshots'
            )
        ).Path
        $playwrightRunArgs += @(
            '--volume',
            "${snapshotSource}:/app/tests/visual.spec.js-snapshots:rw"
        )
    }
    $playwrightRunArgs += @('playwright', 'sh', '-c', $cmd)

    Write-Host "==> Running: $cmd" -ForegroundColor Cyan
    docker @composeArgs @playwrightRunArgs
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
            docker @composeArgs down --volumes --remove-orphans --rmi local
            if ($LASTEXITCODE -ne 0) {
                Write-Warning "E2E service cleanup failed for docker compose -f `"$composeFile`" -p `"$e2eProjectName`". Inspect without Compose interpolation: docker ps --all --filter `"label=com.docker.compose.project=$e2eProjectName`""
                $exitCode = 1
            }
        }
    }
    finally {
        if ($hadPreviousRateLimit) {
            $env:RATELIMIT_ENABLED = $previousRateLimit
        } else {
            Remove-Item Env:RATELIMIT_ENABLED -ErrorAction SilentlyContinue
        }

        if ($hadPreviousComposeDisableEnvFile) {
            $env:COMPOSE_DISABLE_ENV_FILE = $previousComposeDisableEnvFile
        } else {
            Remove-Item Env:COMPOSE_DISABLE_ENV_FILE -ErrorAction SilentlyContinue
        }

        foreach ($name in $composeEnvironmentDefaults.Keys) {
            $previous = $previousComposeEnvironment[$name]
            if ($previous.Exists) {
                Set-Item -LiteralPath "Env:$name" -Value $previous.Value
            } else {
                Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
            }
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
