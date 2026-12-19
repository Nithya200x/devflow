#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Starts Grafana Alloy to scrape the DevFlow /metrics endpoint and remote_write to Grafana Cloud.

.DESCRIPTION
    This script runs Grafana Alloy (the successor to Promtail/Agent) configured to:
    1. Scrape the DevFlow backend /metrics endpoint
    2. Remote write metrics to Grafana Cloud Prometheus
    3. Uses credentials from environment variables only

.REQUIREMENTS
    - Grafana Alloy installed (https://grafana.com/docs/alloy/latest/set-up/install/)
    - Environment variables set:
        ALLOY_GRAFANA_CLOUD_PROMETHEUS_URL    - e.g., https://prometheus-prod-XX-prod-region.grafana.net/api/prom
        ALLOY_GRAFANA_CLOUD_PROMETHEUS_USER   - Numeric user ID from Grafana Cloud
        ALLOY_GRAFANA_CLOUD_PROMETHEUS_PASS   - Access Policy token with metrics:write scope
        ALLOY_DEVFLOW_METRICS_URL             - e.g., http://localhost:5000/metrics (or Render URL)

.EXAMPLE
    $env:ALLOY_GRAFANA_CLOUD_PROMETHEUS_URL = "https://prometheus-prod-43-prod-ap-south-1.grafana.net/api/prom"
    $env:ALLOY_GRAFANA_CLOUD_PROMETHEUS_USER = "123456"
    $env:ALLOY_GRAFANA_CLOUD_PROMETHEUS_PASS = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
    $env:ALLOY_DEVFLOW_METRICS_URL = "https://devflow.example.com/metrics"
    .\scripts\start-alloy.ps1

.NOTES
    For Render deployment, use the external URL for ALLOY_DEVFLOW_METRICS_URL.
    The Alloy config file is generated at $env:TEMP\alloy-config.alloy
#>

param()

$ErrorActionPreference = "Stop"

# Required environment variables
$requiredVars = @(
    "ALLOY_GRAFANA_CLOUD_PROMETHEUS_URL",
    "ALLOY_GRAFANA_CLOUD_PROMETHEUS_USER",
    "ALLOY_GRAFANA_CLOUD_PROMETHEUS_PASS",
    "ALLOY_DEVFLOW_METRICS_URL"
)

$missing = @()
foreach ($var in $requiredVars) {
    if (-not [string]::IsNullOrEmpty($env:$var)) { continue }
    $missing += $var
}

if ($missing.Count -gt 0) {
    Write-Error "Missing required environment variables: $($missing -join ', ')"
    Write-Host "Set them and re-run:" -ForegroundColor Yellow
    foreach ($v in $missing) { Write-Host "  $env:$v = '...'" }
    exit 1
}

# Generate Alloy config
$configPath = Join-Path $env:TEMP "alloy-config.alloy"
$config = @"
prometheus.scrape "devflow" {
  targets = [
    { "__address__" = "$($env:ALLOY_DEVFLOW_METRICS_URL.Replace('http://', '').Replace('https://', '').Replace('/metrics', ''))" }
  ]
  metrics_path = "/metrics"
  scrape_interval = "15s"
  scrape_timeout = "10s"
}

prometheus.remote_write "grafana_cloud" {
  endpoint {
    url = "$($env:ALLOY_GRAFANA_CLOUD_PROMETHEUS_URL)"
    basic_auth {
      username = "$($env:ALLOY_GRAFANA_CLOUD_PROMETHEUS_USER)"
      password = "$($env:ALLOY_GRAFANA_CLOUD_PROMETHEUS_PASS)"
    }
  }
  external_labels = {
    cluster = "devflow"
    environment = "$($env:FLASK_ENV ?? 'production')"
  }
}

prometheus.exporter.unix "localhost" {
  // Optional: export node metrics if needed
}
"@

$config | Out-File -FilePath $configPath -Encoding utf8
Write-Host "Generated Alloy config at $configPath" -ForegroundColor Green

# Check if alloy is available
$alloyCmd = "alloy"
if (-not (Get-Command $alloyCmd -ErrorAction SilentlyContinue)) {
    # Try common install locations
    $possible = @(
        "C:\Program Files\Grafana Alloy\alloy.exe",
        "C:\Program Files\Grafana\Alloy\alloy.exe",
        "/usr/bin/alloy",
        "/opt/alloy/alloy"
    )
    foreach ($p in $possible) {
        if (Test-Path $p) { $alloyCmd = $p; break }
    }
}

if (-not (Get-Command $alloyCmd -ErrorAction SilentlyContinue)) {
    Write-Error "Grafana Alloy not found in PATH. Install from https://grafana.com/docs/alloy/latest/set-up/install/"
    exit 1
}

Write-Host "Starting Grafana Alloy with config: $configPath" -ForegroundColor Cyan
Write-Host "Scraping: $($env:ALLOY_DEVFLOW_METRICS_URL)" -ForegroundColor Gray
Write-Host "Remote writing to: $($env:ALLOY_GRAFANA_CLOUD_PROMETHEUS_URL)" -ForegroundColor Gray
Write-Host "Press Ctrl+C to stop" -ForegroundColor Gray

& $alloyCmd run $configPath
