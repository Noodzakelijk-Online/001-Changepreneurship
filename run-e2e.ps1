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
        phase2  — Phase 2 submit, persistence, and venture-profile UI contract
        phase3  — focused backend-to-UI Phase 3 verdict contract
        builder — compiled Builder recovery and the real first-value journey
        phase116 — focused Phase 116 browser acceptance tests
        compat  — focused Chromium, Firefox, and WebKit compatibility smoke
        ci      — smoke, critical, first-value, Builder recovery and compatibility in one isolated stack
        visual  — @visual screenshot regression tests

.PARAMETER UpdateSnapshots
    Pass this flag to regenerate visual baselines.

.EXAMPLE
    .\run-e2e.ps1
    .\run-e2e.ps1 -Suite smoke
    .\run-e2e.ps1 -Suite phase2
    .\run-e2e.ps1 -Suite phase3
    .\run-e2e.ps1 -Suite visual -UpdateSnapshots
#>
param(
    [ValidateSet('all', 'smoke', 'phase2', 'phase3', 'builder', 'phase116', 'compat', 'ci', 'visual')]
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
    E2E_NETWORK_SUBNET = '10.253.189.0/24'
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

function ConvertTo-IPv4CidrBounds([string]$Cidr) {
    $parts = $Cidr -split '/', 2
    if ($parts.Count -ne 2) { return $null }
    try {
        $address = [System.Net.IPAddress]::Parse($parts[0])
        $prefix = [int]$parts[1]
    } catch {
        return $null
    }
    if ($address.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork -or
        $prefix -lt 0 -or $prefix -gt 32) { return $null }

    $bytes = $address.GetAddressBytes()
    $value = ([uint64]$bytes[0] * 16777216) +
        ([uint64]$bytes[1] * 65536) +
        ([uint64]$bytes[2] * 256) +
        [uint64]$bytes[3]
    $size = [uint64][math]::Pow(2, 32 - $prefix)
    $first = [uint64]([math]::Floor($value / $size) * $size)
    return @{ First = $first; Last = ($first + $size - 1) }
}

function Test-IPv4CidrsOverlap([string]$Left, [string]$Right) {
    $leftRange = ConvertTo-IPv4CidrBounds $Left
    $rightRange = ConvertTo-IPv4CidrBounds $Right
    if (-not $leftRange -or -not $rightRange) { return $false }
    return $leftRange.First -le $rightRange.Last -and
        $rightRange.First -le $leftRange.Last
}

function Get-AvailableE2ENetworkSubnet {
    $occupiedSubnets = [System.Collections.Generic.List[string]]::new()
    foreach ($networkId in (docker network ls --quiet)) {
        if (-not $networkId) { continue }
        foreach ($subnet in (docker network inspect --format '{{range .IPAM.Config}}{{.Subnet}}{{"\n"}}{{end}}' $networkId)) {
            if ($subnet -match '^\d+\.\d+\.\d+\.\d+/\d+$') {
                $occupiedSubnets.Add($subnet.Trim())
            }
        }
    }

    # Docker may choose a subnet that overlaps a VPN or host route even if no
    # container network currently uses it. Include host routes when available.
    if (Get-Command Get-NetRoute -ErrorAction SilentlyContinue) {
        foreach ($route in (Get-NetRoute -AddressFamily IPv4 -ErrorAction SilentlyContinue)) {
            $prefix = [string]$route.DestinationPrefix
            if ($prefix -match '^\d+\.\d+\.\d+\.\d+/\d+$' -and $prefix -ne '0.0.0.0/0') {
                $occupiedSubnets.Add($prefix)
            }
        }
    } elseif (Get-Command ip -ErrorAction SilentlyContinue) {
        foreach ($route in (ip -o -4 route show)) {
            $prefix = ($route -split '\s+')[0]
            if ($prefix -match '^\d+\.\d+\.\d+\.\d+/\d+$' -and $prefix -ne 'default') {
                $occupiedSubnets.Add($prefix)
            }
        }
    }

    # Use a private /24 from a dedicated range, selecting an unused slice for
    # this Docker host instead of exhausting the daemon's predefined pools.
    $firstOctet = Get-Random -Minimum 1 -Maximum 255
    for ($offset = 0; $offset -lt 254; $offset++) {
        $thirdOctet = (($firstOctet - 1 + $offset) % 254) + 1
        $candidate = "10.253.$thirdOctet.0/24"
        $overlaps = $false
        foreach ($occupied in $occupiedSubnets) {
            if (Test-IPv4CidrsOverlap $candidate $occupied) {
                $overlaps = $true
                break
            }
        }
        if (-not $overlaps) { return $candidate }
    }
    throw 'No unused 10.253.x.0/24 subnet is available for the isolated E2E network.'
}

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
    $env:E2E_NETWORK_SUBNET = Get-AvailableE2ENetworkSubnet
    Write-Host "    Isolated E2E subnet: $env:E2E_NETWORK_SUBNET" -ForegroundColor DarkGray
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
        'phase2' { "$playwrightCli test tests/change-impact-flow.spec.js --grep 'Phase 2 reviews'" }
        'phase3' { "$playwrightCli test tests/data-contract.spec.js --grep phase3" }
        'builder' { "$playwrightCli test tests/venture-module-loading.spec.js tests/first-value-journey.spec.js" }
        'phase116' { "$playwrightCli test --grep @phase116" }
        'compat' { "$playwrightCli test --config=compat.config.js" }
        'ci' {
            "$playwrightCli test --grep `"@smoke|@phase116|@queue|@critical|@first-value|@builder-modules`" && " +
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
                'phase2' { 'Phase 2 reviews' }
                'phase3' { 'phase3' }
                'builder' { '@builder-modules|@first-value' }
                'phase116' { '@phase116' }
                'ci' { '@smoke|@phase116|@queue|@critical|@first-value|@builder-modules' }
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
