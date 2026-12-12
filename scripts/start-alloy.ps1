#requires -Version 5.1
<#
.SYNOPSIS
    Starts Grafana Alloy to scrape DevFlow backend /metrics and remote-write to Grafana Cloud.

.DESCRIPTION
    - Locates the project root and the Alloy executable.
    - Loads PROMETHEUS_URL / PROMETHEUS_USERNAME / PROMETHEUS_PASSWORD from backend/.env.
    - Derives the Grafana Cloud remote-write URL (query base + /push).
    - Validates the Alloy configuration before starting.
    - Uses a persistent storage directory under %LOCALAPPDATA% (outside the repo).
    - Prevents duplicate Alloy instances.
    - Never prints credentials.

.PARAMETER ValidateOnly
    Validate the configuration and exit without starting Alloy.

.PARAMETER Background
    Start Alloy as a hidden background process and return the PID.
    Otherwise Alloy runs in the foreground until Ctrl+C.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\start-alloy.ps1
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\start-alloy.ps1 -ValidateOnly
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\start-alloy.ps1 -Background
#>
[CmdletBinding()]
param(
    [switch]$ValidateOnly,
    [switch]$Background
)

$ErrorActionPreference = 'Stop'

function Stop-WithError {
    param([string]$Message)
    Write-Error $Message
    exit 1
}

function Read-DotEnvFile {
    param([string]$Path)
    $values = @{}
    foreach ($raw in Get-Content -LiteralPath $Path) {
        $line = $raw.Trim().TrimStart([char]0xFEFF)
        if ($line -eq '' -or $line.StartsWith('#')) { continue }
        if ($line -match '^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') {
            $key = $Matches[1]
            $val = $Matches[2]
            if ($val.Length -ge 2 -and (
                    ($val[0] -eq '"' -and $val[-1] -eq '"') -or
                    ($val[0] -eq "'" -and $val[-1] -eq "'"))) {
                $quote = $val[0]
                $val = $val.Substring(1, $val.Length - 2)
                if ($quote -eq '"') {
                    $val = $val.Replace('\"', '"').Replace('\\', '\').Replace('\n', "`n").Replace('\t', "`t")
                }
            } else {
                $comment = $val.IndexOf(' #')
                if ($comment -ge 0) { $val = $val.Substring(0, $comment) }
                $val = $val.Trim()
            }
            $values[$key] = $val
        }
    }
    return $values
}

function Resolve-RemoteWriteUrl {
    param([string]$QueryUrl)
    $base = $QueryUrl.Trim().TrimEnd('/')
    if ($base -notmatch '/api/prom') {
        if ($base -match 'grafana') { $base = $base + '/api/prom' }
    }
    if ($base -match '/api/prom/push$') { return $base }
    if ($base -match '/api/prom$') { return $base + '/push' }
    $idx = $base.IndexOf('/api/prom')
    if ($idx -ge 0) { $base = $base.Substring(0, $idx + '/api/prom'.Length) }
    return $base + '/push'
}

# --- 1. Project root ---------------------------------------------------------
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
if (-not (Test-Path -LiteralPath (Join-Path $ProjectRoot 'backend'))) {
    Stop-WithError "Could not locate project root from script path: $ScriptDir"
}

# --- 2. Alloy executable -----------------------------------------------------
$AlloyCandidates = @(
    (Join-Path $env:LOCALAPPDATA 'Grafana\Alloy\alloy.exe'),
    (Join-Path $env:LOCALAPPDATA 'GrafanaLabs\Alloy\alloy.exe'),
    'C:\Program Files\GrafanaLabs\Alloy\alloy.exe',
    'C:\Program Files\Grafana\Alloy\alloy.exe'
)
$AlloyExe = $null
if ($env:ALLOY_EXE -and (Test-Path -LiteralPath $env:ALLOY_EXE)) {
    $AlloyExe = $env:ALLOY_EXE
} else {
    foreach ($candidate in $AlloyCandidates) {
        if (Test-Path -LiteralPath $candidate) { $AlloyExe = $candidate; break }
    }
}
if (-not $AlloyExe) {
    $cmd = Get-Command alloy -ErrorAction SilentlyContinue
    if ($cmd) { $AlloyExe = $cmd.Source }
}
if (-not $AlloyExe) {
    Stop-WithError ("Grafana Alloy not found. Expected at {0} or set ALLOY_EXE." -f $AlloyCandidates[0])
}

# --- 3. Config + env ---------------------------------------------------------
$ConfigPath = Join-Path $ProjectRoot 'monitoring\alloy\config.alloy'
if (-not (Test-Path -LiteralPath $ConfigPath)) {
    Stop-WithError "Alloy config not found: $ConfigPath"
}

$EnvPath = Join-Path $ProjectRoot 'backend\.env'
if (-not (Test-Path -LiteralPath $EnvPath)) {
    Stop-WithError "backend/.env not found: $EnvPath"
}

$dotenv = Read-DotEnvFile -Path $EnvPath

$PromUrl  = if ($dotenv.ContainsKey('PROMETHEUS_URL'))      { $dotenv['PROMETHEUS_URL'] }      else { $env:PROMETHEUS_URL }
$PromUser = if ($dotenv.ContainsKey('PROMETHEUS_USERNAME')) { $dotenv['PROMETHEUS_USERNAME'] } else { $env:PROMETHEUS_USERNAME }
$PromPass = if ($dotenv.ContainsKey('PROMETHEUS_PASSWORD')) { $dotenv['PROMETHEUS_PASSWORD'] } else { $env:PROMETHEUS_PASSWORD }
$BackendPort = if ($dotenv.ContainsKey('PORT')) { $dotenv['PORT'] } else { $env:PORT }
if (-not $BackendPort) { $BackendPort = '5000' }

$missing = @()
if (-not $PromUrl)  { $missing += 'PROMETHEUS_URL' }
if (-not $PromUser) { $missing += 'PROMETHEUS_USERNAME' }
if (-not $PromPass) { $missing += 'PROMETHEUS_PASSWORD' }
if ($missing.Count -gt 0) {
    Stop-WithError ("Missing required variables in backend/.env: {0}. Add them and retry." -f ($missing -join ', '))
}

$RemoteWriteUrl = Resolve-RemoteWriteUrl -QueryUrl $PromUrl

# Export for the Alloy child process only (never printed).
$env:GRAFANA_PROMETHEUS_REMOTE_WRITE_URL = $RemoteWriteUrl
$env:PROMETHEUS_USERNAME = $PromUser
$env:PROMETHEUS_PASSWORD = $PromPass

# --- 4. Persistent storage / logs outside the repo --------------------------
$StateRoot  = Join-Path $env:LOCALAPPDATA 'DevFlow\alloy'
$StoragePath = Join-Path $StateRoot 'data'
$LogDir      = Join-Path $StateRoot 'logs'
New-Item -ItemType Directory -Force -Path $StoragePath | Out-Null
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

# --- 5. Duplicate / port guards ---------------------------------------------
$running = Get-CimInstance Win32_Process -Filter "Name = 'alloy.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -and $_.CommandLine -match '\brun\b' -and $_.CommandLine -match [regex]::Escape($ConfigPath) }
if ($running) {
    $pids = ($running | ForEach-Object { $_.ProcessId }) -join ', '
    Write-Host "Alloy is already running for this config (PID: $pids). Not starting a duplicate."
    exit 0
}

$portInUse = Get-NetTCPConnection -LocalPort 12345 -State Listen -ErrorAction SilentlyContinue
if ($portInUse) {
    Stop-WithError "Port 127.0.0.1:12345 is already in use. Stop the other process or change the Alloy listen address."
}

if ($BackendPort -ne '5000') {
    Write-Warning "backend/.env PORT=$BackendPort, but monitoring/alloy/config.alloy scrapes 127.0.0.1:5000. Update the config target if the backend port changed."
}

$remoteUri = [uri]$RemoteWriteUrl
Write-Host ("Alloy executable : {0}" -f $AlloyExe)
Write-Host ("Config           : {0}" -f $ConfigPath)
Write-Host ("Remote-write     : {0}://{1}{2}" -f $remoteUri.Scheme, $remoteUri.Host, $remoteUri.AbsolutePath)
Write-Host ("Storage path     : {0}" -f $StoragePath)
Write-Host ("Credentials      : PROMETHEUS_USERNAME/PASSWORD loaded (values hidden)")

# --- 6. Validate configuration ----------------------------------------------
Write-Host "Validating Alloy configuration..."
& $AlloyExe validate $ConfigPath | Out-Null
if ($LASTEXITCODE -ne 0) {
    Stop-WithError "Alloy configuration validation failed (exit $LASTEXITCODE)."
}
Write-Host "Configuration is valid."

if ($ValidateOnly) { exit 0 }

# --- 7. Start Alloy ----------------------------------------------------------
$alloyArgs = @(
    'run',
    ("--storage.path={0}" -f $StoragePath),
    '--server.http.listen-addr=127.0.0.1:12345',
    '--disable-reporting',
    $ConfigPath
)

if ($Background) {
    $outLog = Join-Path $LogDir 'alloy.out.log'
    $errLog = Join-Path $LogDir 'alloy.err.log'
    Remove-Item -LiteralPath $outLog, $errLog -ErrorAction SilentlyContinue
    $proc = Start-Process -FilePath $AlloyExe -ArgumentList $alloyArgs -PassThru -WindowStyle Hidden `
        -RedirectStandardOutput $outLog -RedirectStandardError $errLog
    Start-Sleep -Seconds 2
    if ($proc.HasExited) {
        $tail = Get-Content -LiteralPath $errLog -Tail 20 -ErrorAction SilentlyContinue
        Stop-WithError ("Alloy exited immediately (code {0}). Log tail:`n{1}" -f $proc.ExitCode, ($tail -join "`n"))
    }
    Write-Host ("Alloy started in background. PID: {0}" -f $proc.Id)
    Write-Host ("Logs: {0}" -f $errLog)
} else {
    Write-Host "Starting Alloy in foreground. Press Ctrl+C to stop."
    & $AlloyExe @alloyArgs
}
