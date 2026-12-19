#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Sends ~200 mixed requests to a base URL to generate metrics for demo purposes.

.DESCRIPTION
    This script generates traffic against the DevFlow API to populate the metrics
    endpoint (/api/v1/metrics/summary) and Grafana dashboards with realistic data.
    It sends a mix of:
    - Login requests
    - Health checks
    - Deployment queries
    - Incident queries
    - Deliberate 404s to generate error rate

.PARAMETER BaseUrl
    The base URL of the DevFlow backend (e.g., http://localhost:5000)

.PARAMETER Count
    Number of requests to send (default: 200)

.PARAMETER Concurrency
    Number of concurrent request workers (default: 4)

.EXAMPLE
    .\scripts\traffic.ps1 -BaseUrl http://localhost:5000
    .\scripts\traffic.ps1 -BaseUrl https://devflow.example.com -Count 500 -Concurrency 8
#>

param(
    [Parameter(Mandatory=$true)]
    [string]$BaseUrl,

    [int]$Count = 200,
    [int]$Concurrency = 4
)

$ErrorActionPreference = "Continue"

Write-Host "=== DevFlow Traffic Generator ===" -ForegroundColor Cyan
Write-Host "Target: $BaseUrl" -ForegroundColor Gray
Write-Host "Requests: $Count" -ForegroundColor Gray
Write-Host "Concurrency: $Concurrency" -ForegroundColor Gray
Write-Host ""

# Ensure base URL doesn't have trailing slash
$BaseUrl = $BaseUrl.TrimEnd('/')

# First, try to get a JWT token by logging in
$token = $null
try {
    $loginBody = @{
        username = "admin"
        password = "admin123"
    } | ConvertTo-Json

    $loginResp = Invoke-RestMethod -Method Post -Uri "$BaseUrl/api/v1/auth/login" -Body $loginBody -ContentType "application/json" -ErrorAction Stop
    $token = $loginResp.access_token
    Write-Host "Authenticated as admin" -ForegroundColor Green
} catch {
    Write-Warning "Login failed (using unauthenticated requests): $($_.Exception.Message)"
}

$headers = @{}
if ($token) {
    $headers["Authorization"] = "Bearer $token"
}

# Endpoints to hit with weights
$endpoints = @(
    @{ Path = "/health"; Method = "Get"; Weight = 20; Auth = $false },
    @{ Path = "/api/v1/metrics/summary"; Method = "Get"; Weight = 15; Auth = $true },
    @{ Path = "/api/v1/deployments"; Method = "Get"; Weight = 15; Auth = $true },
    @{ Path = "/api/v1/incidents"; Method = "Get"; Weight = 15; Auth = $true },
    @{ Path = "/api/v1/projects"; Method = "Get"; Weight = 10; Auth = $true },
    @{ Path = "/api/v1/analytics/dashboard?days=7"; Method = "Get"; Weight = 10; Auth = $true },
    @{ Path = "/api/v1/orchestration/dashboard"; Method = "Get"; Weight = 5; Auth = $true },
    @{ Path = "/api/v1/prometheus/health"; Method = "Get"; Weight = 5; Auth = $false },
    # Deliberate 404s to generate error rate
    @{ Path = "/api/v1/nonexistent"; Method = "Get"; Weight = 2; Auth = $true },
    @{ Path = "/api/v1/deployments/999999"; Method = "Get"; Weight = 2; Auth = $true },
    @{ Path = "/api/v1/incidents/NOTFOUND"; Method = "Get"; Weight = 1; Auth = $true },
)

# Flatten endpoints by weight
$requestPool = @()
foreach ($ep in $endpoints) {
    for ($i = 0; $i -lt $ep.Weight; $i++) {
        $requestPool += $ep
    }
}

# Shuffle
$requestPool = $requestPool | Sort-Object { Get-Random }

# Limit to requested count
$requestPool = $requestPool[0..([math]::Min($Count, $requestPool.Count) - 1)]

Write-Host "Sending $($requestPool.Count) requests..." -ForegroundColor Yellow

$successCount = 0
$errorCount = 0
$startTime = Get-Date

# Use a runspace pool for concurrency
$runspacePool = [System.Management.Automation.Runspaces.RunspaceFactory]::CreateRunspacePool(1, $Concurrency)
$runspacePool.Open()

$jobs = @()
$completed = 0

foreach ($req in $requestPool) {
    $job = [PowerShell]::Create().AddScript({
        param($BaseUrl, $Path, $Method, $Headers, $Auth)
        try {
            $uri = "$BaseUrl$Path"
            $h = @{}
            if ($Auth -and $Headers["Authorization"]) {
                $h["Authorization"] = $Headers["Authorization"]
            }
            $resp = Invoke-RestMethod -Method $Method -Uri $uri -Headers $h -ErrorAction Stop -TimeoutSec 10
            return @{ Success = $true; StatusCode = 200; Path = $Path }
        } catch {
            return @{ Success = $false; StatusCode = $_.Exception.Response.StatusCode.value__; Path = $Path; Error = $_.Exception.Message }
        }
    }).AddArgument($BaseUrl).AddArgument($req.Path).AddArgument($req.Method).AddArgument($headers).AddArgument($req.Auth)
    $job.RunspacePool = $runspacePool
    $jobs += @{ Job = $job; Handle = $job.BeginInvoke() }
}

# Collect results
foreach ($j in $jobs) {
    $result = $j.Job.EndInvoke($j.Handle)
    if ($result.Success) {
        $successCount++
        Write-Host "  ✓ $($result.Path) - 200" -ForegroundColor Green
    } else {
        $errorCount++
        Write-Host "  ✗ $($result.Path) - $($result.StatusCode) - $($result.Error)" -ForegroundColor Red
    }
    $completed++
    $percent = [math]::Round($completed / $requestPool.Count * 100, 1)
    Write-Progress -Activity "Sending requests" -Status "$completed / $($requestPool.Count) ($percent%)" -PercentComplete $percent
}

$runspacePool.Close()
$runspacePool.Dispose()

$elapsed = (Get-Date) - $startTime
Write-Host ""
Write-Host "=== Summary ===" -ForegroundColor Cyan
Write-Host "Total: $($requestPool.Count)" -ForegroundColor Gray
Write-Host "Success: $successCount" -ForegroundColor Green
Write-Host "Errors: $errorCount" -ForegroundColor Red
Write-Host "Elapsed: $([math]::Round($elapsed.TotalSeconds, 1))s" -ForegroundColor Gray
Write-Host "RPS: $([math]::Round($requestPool.Count / $elapsed.TotalSeconds, 1))" -ForegroundColor Gray
Write-Host ""
Write-Host "Metrics updated. Check /api/v1/metrics/summary and Grafana dashboards." -ForegroundColor Cyan
