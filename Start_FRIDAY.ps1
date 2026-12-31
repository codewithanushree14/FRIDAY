Set-Location $PSScriptRoot
# FRIDAY startup logging
$logFolder = Join-Path $PSScriptRoot "logs"

New-Item -ItemType Directory `
    -Path $logFolder -Force | Out-Null

$logFile = Join-Path $logFolder "friday-startup.log"

function Write-FridayLog {
    param([string]$Message)

    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

    Add-Content -Path $logFile `
        -Value "[$timestamp] $Message"
}

Write-FridayLog "Launcher activated."
# Prevent simultaneous FRIDAY launches
$createdNew = $false

$launchMutex = [System.Threading.Mutex]::new(
    $true,
    "Local\FRIDAY_Launcher",
    [ref]$createdNew
)

if (-not $createdNew) {
    $launchMutex.Dispose()
    exit
}

$Host.UI.RawUI.WindowTitle = "FRIDAY Launcher"

if (Test-Path "friday-processes.json") {

    try {
        $backendHealth = Invoke-RestMethod `
            -Uri "http://127.0.0.1:8000/health" `
            -TimeoutSec 3 `
            -ErrorAction Stop

        $frontendHealth = Invoke-WebRequest `
            -Uri "http://localhost:5173" `
            -UseBasicParsing `
            -TimeoutSec 3 `
            -ErrorAction Stop

        Write-Host "FRIDAY is already running." `
            -ForegroundColor Green

        Start-Process "http://localhost:5173"
        exit
    }
    catch {
    Write-Host "Checking previous FRIDAY session..." -ForegroundColor Yellow

    $ports = Get-NetTCPConnection `
        -LocalPort 8000,5173 `
        -State Listen `
        -ErrorAction SilentlyContinue

    if ($ports) {
        Write-Host "A server is still running. Check FRIDAY before restarting."
        exit
    }

    Write-Host "Removing inactive session record..."
    Remove-Item "friday-processes.json" -ErrorAction Stop

    Write-Host "Preparing fresh FRIDAY session..." -ForegroundColor Cyan
}
}

Write-Host "Starting FRIDAY..." -ForegroundColor Cyan

$pythonExe = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    Write-Host "Python environment not found at $pythonExe" -ForegroundColor Red
    Write-Host "Create it with:  python -m venv .venv; .venv\Scripts\python -m pip install -r backend\requirements.txt"
    Write-FridayLog "ERROR: .venv python missing; aborting start."
    exit 1
}
if (-not (Test-Path "$PSScriptRoot\frontend\node_modules")) {
    Write-Host "Frontend dependencies missing. Run: cd frontend; npm ci" -ForegroundColor Red
    Write-FridayLog "ERROR: frontend\node_modules missing; aborting start."
    exit 1
}

# Per-session API token: generated here, inherited by both child processes
# (backend reads FRIDAY_API_TOKEN, Vite exposes VITE_FRIDAY_TOKEN to the
# frontend). Never written to disk or committed.
$fridayToken = [Guid]::NewGuid().ToString("N")
$env:FRIDAY_API_TOKEN = $fridayToken
$env:VITE_FRIDAY_TOKEN = $fridayToken

# Loopback-only binds are explicit: the API must never listen on LAN.
$backend = Start-Process `
    -FilePath $pythonExe `
    -ArgumentList "-m uvicorn backend.main:app --host 127.0.0.1 --port 8000" `
    -WorkingDirectory $PSScriptRoot `
    -WindowStyle Minimized `
    -PassThru

$frontend = Start-Process `
    -FilePath "cmd.exe" `
    -ArgumentList "/c npm.cmd run dev -- --strictPort --host 127.0.0.1" `
    -WorkingDirectory "$PSScriptRoot\frontend" `
    -WindowStyle Minimized `
    -PassThru

@{
    backend = $backend.Id
    frontend = $frontend.Id
    backendStarted = $backend.StartTime.ToString("o")
    frontendStarted = $frontend.StartTime.ToString("o")
} | ConvertTo-Json | Set-Content "friday-processes.json"

Write-Host "Waiting for FRIDAY servers..." -ForegroundColor Cyan

$ready = $false
$deadline = (Get-Date).AddSeconds(60)

while ((Get-Date) -lt $deadline) {
    try {
        $backendHealth = Invoke-RestMethod `
            -Uri "http://127.0.0.1:8000/health" `
            -TimeoutSec 2 `
            -ErrorAction Stop

        $frontendHealth = Invoke-WebRequest `
            -Uri "http://localhost:5173" `
            -UseBasicParsing `
            -TimeoutSec 2 `
            -ErrorAction Stop

        $ready = $true
        break
    }
    catch {
        Start-Sleep -Seconds 1
    }
}

if ($ready) {
    Write-FridayLog "Backend and frontend are online."
    Write-Host "FRIDAY is online." -ForegroundColor Green
    Start-Process "http://localhost:5173"
}
else {
    Write-Host "FRIDAY startup timed out." -ForegroundColor Red
    Write-FridayLog "ERROR: Server startup timed out."
    Write-Host "Please check the backend and frontend servers."
}