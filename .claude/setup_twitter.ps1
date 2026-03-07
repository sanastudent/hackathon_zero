# Twitter/X MCP Setup Script
# One-command setup: starts server, opens browser, guides login
# Usage: powershell -File .claude\setup_twitter.ps1

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ClaudeDir = $PSScriptRoot
$ServerScript = Join-Path $ClaudeDir "twitter_playwright_mcp.py"
$SessionDir = Join-Path $ProjectRoot "Secure\twitter_session"
$SessionStateFile = Join-Path $SessionDir "session_state.json"
$LogDir = Join-Path $ProjectRoot "Logs"
$DebugLog = Join-Path $LogDir "twitter_debug.log"

Write-Host ""
Write-Host "+============================================================+" -ForegroundColor Cyan
Write-Host "|     Twitter/X MCP - One-Command Setup                      |" -ForegroundColor Cyan
Write-Host "+============================================================+" -ForegroundColor Cyan
Write-Host ""

# Step 1: Check Python
Write-Host "[1/5] Checking Python..." -ForegroundColor Yellow
try {
    $pyVersion = python --version 2>&1
    Write-Host "  OK: $pyVersion" -ForegroundColor Green
} catch {
    Write-Host "  FAIL: Python not found. Install Python 3.10+ first." -ForegroundColor Red
    exit 1
}

# Step 2: Check dependencies
Write-Host "[2/5] Checking dependencies..." -ForegroundColor Yellow
$missingDeps = @()
$mcpOk = python -c "import mcp" 2>$null; if ($LASTEXITCODE -ne 0) { $missingDeps += "mcp[cli]" }
$pwOk = python -c "import playwright" 2>$null; if ($LASTEXITCODE -ne 0) { $missingDeps += "playwright" }

if ($missingDeps.Count -gt 0) {
    Write-Host "  Installing missing: $($missingDeps -join ', ')" -ForegroundColor Yellow
    foreach ($dep in $missingDeps) {
        pip install $dep 2>&1 | Out-Null
    }
    if ($missingDeps -contains "playwright") {
        Write-Host "  Installing Chromium browser..." -ForegroundColor Yellow
        playwright install chromium 2>&1 | Out-Null
    }
    Write-Host "  Dependencies installed." -ForegroundColor Green
} else {
    Write-Host "  OK: All dependencies present." -ForegroundColor Green
}

# Step 3: Check existing session
Write-Host "[3/5] Checking existing session..." -ForegroundColor Yellow
$hasSession = $false
if (Test-Path $SessionStateFile) {
    try {
        $stateData = Get-Content $SessionStateFile -Raw | ConvertFrom-Json
        $cookies = $stateData.cookies
        $twCookies = $cookies | Where-Object { $_.domain -match "twitter|x\.com" }
        if ($twCookies.Count -gt 0) {
            $hasSession = $true
            $fileAge = [math]::Round(((Get-Date) - (Get-Item $SessionStateFile).LastWriteTime).TotalHours, 1)
            Write-Host "  OK: Session found ($($twCookies.Count) Twitter/X cookies, ${fileAge}h old)" -ForegroundColor Green
            Write-Host "  Browser should open directly to Twitter/X (no login needed)." -ForegroundColor Green
        } else {
            Write-Host "  Session file exists but no Twitter/X cookies. Login required." -ForegroundColor Yellow
        }
    } catch {
        Write-Host "  Session file corrupt. Login required." -ForegroundColor Yellow
    }
} else {
    Write-Host "  No session found. Login will be required." -ForegroundColor Yellow
}

# Step 4: Create directories
Write-Host "[4/5] Preparing directories..." -ForegroundColor Yellow
if (-not (Test-Path $SessionDir)) { New-Item -ItemType Directory -Path $SessionDir -Force | Out-Null }
if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }
Write-Host "  OK: Session dir: $SessionDir" -ForegroundColor Green
Write-Host "  OK: Log dir: $LogDir" -ForegroundColor Green

# Step 5: Start server
Write-Host "[5/5] Starting Twitter/X MCP server..." -ForegroundColor Yellow
Write-Host ""

if (-not $hasSession) {
    Write-Host "+------------------------------------------------------------+" -ForegroundColor Magenta
    Write-Host "|  A browser window will open. Log into Twitter/X:           |" -ForegroundColor Magenta
    Write-Host "|    1. Enter your username/email and password               |" -ForegroundColor Magenta
    Write-Host "|    2. Complete any 2FA prompts if required                 |" -ForegroundColor Magenta
    Write-Host "|    3. Wait for the home timeline to load fully             |" -ForegroundColor Magenta
    Write-Host "|    4. Session saves automatically after login              |" -ForegroundColor Magenta
    Write-Host "+------------------------------------------------------------+" -ForegroundColor Magenta
    Write-Host ""
}

Write-Host "Starting server (Ctrl+C to stop)..." -ForegroundColor Green
Write-Host "Debug log: $DebugLog" -ForegroundColor DarkGray
Write-Host ""

# Set all required environment variables for the MCP server
$env:AUTO_INIT_BROWSER = "true"
$env:SESSION_PATH = $SessionDir
$env:HEADLESS = if ($hasSession) { "true" } else { "false" }
$env:PYTHONUNBUFFERED = "1"
$env:CONNECTION_MONITOR_INTERVAL = "30"
$env:KEEPALIVE_INTERVAL = "10"
$env:SESSION_SAVE_INTERVAL = "120"
$env:RECONNECT_BASE_DELAY = "2"
$env:RECONNECT_MAX_DELAY = "60"
$env:RECONNECT_MAX_ATTEMPTS = "10"

if (-not $hasSession) {
    Write-Host ""
    Write-Host "IMPORTANT: When the browser window opens:" -ForegroundColor Red
    Write-Host "  - Log in using THE PLAYWRIGHT CHROMIUM WINDOW (NOT regular Chrome)" -ForegroundColor Red
    Write-Host "  - Do NOT run 'start chrome https://x.com'" -ForegroundColor Red
    Write-Host "  - The Playwright window title shows 'X' or 'Twitter' in the tab" -ForegroundColor Red
    Write-Host "  - Session saves automatically after successful login" -ForegroundColor Red
    Write-Host ""
}

Write-Host "[Twitter] Launching Playwright browser for Twitter/X..." -ForegroundColor Cyan
python $ServerScript
