# fix_docker.ps1 - Docker Desktop / WSL 2 corruption repair
# Run as Administrator
#
# Problem: Docker Desktop won't open; docker ps returns 500 Internal Server Error
# Root cause: WSL 2 docker-desktop / docker-desktop-data distributions corrupted

#Requires -RunAsAdministrator

$ErrorActionPreference = "Continue"

Write-Host ""
Write-Host "===== Docker WSL Corruption Fix =====" -ForegroundColor White
Write-Host "Run as Administrator required" -ForegroundColor Yellow
Write-Host ""

# Step 1: Kill all Docker processes
Write-Host "[1/9] Stopping Docker processes..." -ForegroundColor Cyan
$dockerProcs = @("Docker Desktop", "com.docker.service", "dockerd", "docker")
foreach ($proc in $dockerProcs) {
    $result = taskkill /F /IM "$proc.exe" 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  Killed: $proc" -ForegroundColor Green
    }
}
Start-Sleep -Seconds 2

# Step 2: Shutdown WSL completely
Write-Host "[2/9] Shutting down WSL..." -ForegroundColor Cyan
wsl --shutdown 2>&1 | Out-Null
Start-Sleep -Seconds 3
Write-Host "  WSL shutdown complete" -ForegroundColor Green

# Step 3: Check WSL status
Write-Host "[3/9] Current WSL distribution status:" -ForegroundColor Cyan
wsl --list --verbose 2>&1

# Step 4: Unregister corrupted Docker WSL distributions
Write-Host "[4/9] Removing corrupted Docker WSL distributions..." -ForegroundColor Yellow
$distros = @("docker-desktop", "docker-desktop-data")
foreach ($distro in $distros) {
    Write-Host "  Unregistering: $distro" -ForegroundColor Yellow
    wsl --unregister $distro 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  Removed: $distro" -ForegroundColor Green
    } else {
        Write-Host "  Skipped (not found): $distro" -ForegroundColor Gray
    }
}

# Step 5: Clean Docker data directory
Write-Host "[5/9] Cleaning Docker AppData..." -ForegroundColor Cyan
$dockerDataPath = Join-Path $env:LOCALAPPDATA "Docker"
if (Test-Path $dockerDataPath) {
    Remove-Item $dockerDataPath -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "  Removed: $dockerDataPath" -ForegroundColor Green
} else {
    Write-Host "  Not found (skipping): $dockerDataPath" -ForegroundColor Gray
}

# Step 6: Restart LxssManager service (WSL host service)
Write-Host "[6/9] Restarting WSL service (LxssManager)..." -ForegroundColor Cyan
net stop LxssManager 2>&1 | Out-Null
Start-Sleep -Seconds 2
net start LxssManager 2>&1 | Out-Null
$svc = Get-Service -Name LxssManager -ErrorAction SilentlyContinue
if ($svc -and $svc.Status -eq "Running") {
    Write-Host "  LxssManager running" -ForegroundColor Green
} else {
    Write-Host "  WARNING: LxssManager may not have started - check Services" -ForegroundColor Yellow
}

# Step 7: Update WSL kernel
Write-Host "[7/9] Updating WSL kernel..." -ForegroundColor Cyan
wsl --update --web-download 2>&1
Write-Host "  WSL update complete" -ForegroundColor Green

# Step 8: Start Docker Desktop
Write-Host "[8/9] Starting Docker Desktop..." -ForegroundColor Green
$dockerExe = "C:\Program Files\Docker\Docker\Docker Desktop.exe"
if (Test-Path $dockerExe) {
    Start-Process $dockerExe
    Write-Host "  Docker Desktop launched" -ForegroundColor Green
} else {
    Write-Host "  ERROR: Docker Desktop not found at: $dockerExe" -ForegroundColor Red
    Write-Host "  Please launch Docker Desktop manually." -ForegroundColor Yellow
}

# Step 9: Wait for Docker daemon and verify
Write-Host "[9/9] Waiting 30s for Docker daemon to start..." -ForegroundColor Cyan
Start-Sleep -Seconds 30

Write-Host ""
Write-Host "===== Verification =====" -ForegroundColor White
$result = docker ps 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "SUCCESS: Docker is running" -ForegroundColor Green
    Write-Host $result
} else {
    Write-Host "WARN: Docker not yet ready (may need more time to initialise)" -ForegroundColor Yellow
    Write-Host $result
    Write-Host ""
    Write-Host "If Docker still fails after a minute:" -ForegroundColor Cyan
    Write-Host "  1. Open Docker Desktop Settings > Resources > WSL Integration" -ForegroundColor White
    Write-Host "  2. Disable and re-enable WSL integration" -ForegroundColor White
    Write-Host "  3. Or reinstall Docker Desktop if error persists" -ForegroundColor White
}

Write-Host ""
Write-Host "===== Fix Complete =====" -ForegroundColor White
