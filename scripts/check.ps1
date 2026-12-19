#!/usr/bin/env pwsh
# Pre-push guard: runs ruff, pytest, npm lint, npm test, npm build
# Exit non-zero on any failure. Run before every push.

param(
    [switch]$SkipBackend,
    [switch]$SkipFrontend
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Definition
$repoRoot = Split-Path -Parent $repoRoot

function Write-Status($msg) {
    Write-Host "=== $msg ===" -ForegroundColor Cyan
}

function Run-BackendChecks {
    Write-Status "Backend: Ruff lint"
    Set-Location "$repoRoot\backend"
    .\.venv\Scripts\python.exe -m ruff check src tests
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Status "Backend: Pytest"
    $env:TESTING = "1"
    $env:JWT_SECRET_KEY = "test-secret-key-for-ci-only-not-for-production"
    $env:TOKEN_ENCRYPTION_KEY = "test-encryption-key-for-ci-only-not-for-production-32chars"
    $env:DATABASE_URL = "sqlite:///:memory:"
    .\.venv\Scripts\python.exe -m pytest tests/ -q
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

function Run-FrontendChecks {
    Write-Status "Frontend: npm lint"
    Set-Location "$repoRoot\frontend"
    npm run lint
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Status "Frontend: npm test"
    npm test
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Status "Frontend: npm build"
    npm run build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host "Pre-push checks starting..." -ForegroundColor Green

if (-not $SkipBackend) {
    Run-BackendChecks
}

if (-not $SkipFrontend) {
    Run-FrontendChecks
}

Write-Host "All pre-push checks passed!" -ForegroundColor Green
exit 0
