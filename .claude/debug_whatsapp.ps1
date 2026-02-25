# WhatsApp MCP Server Debug Script (PowerShell)
# Tests server connectivity and reports status

$ErrorActionPreference = "SilentlyContinue"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir

Write-Host "========================================" -ForegroundColor Cyan
Write-Host " WhatsApp MCP Server Diagnostics" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 1. Check Python
Write-Host "[1/6] Checking Python..." -ForegroundColor Yellow
$python = Get-Command python -ErrorAction SilentlyContinue
if ($python) {
    $pyVersion = python --version 2>&1
    Write-Host "  OK: $pyVersion" -ForegroundColor Green
} else {
    Write-Host "  FAIL: Python not found in PATH" -ForegroundColor Red
    exit 1
}

# 2. Check MCP package
Write-Host "[2/6] Checking mcp[cli] package..." -ForegroundColor Yellow
$mcpCheck = python -c "import mcp; print(mcp.__version__)" 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "  OK: mcp version $mcpCheck" -ForegroundColor Green
} else {
    Write-Host "  FAIL: mcp package not installed" -ForegroundColor Red
    Write-Host "  Fix: pip install 'mcp[cli]'" -ForegroundColor Yellow
}

# 3. Check Playwright
Write-Host "[3/6] Checking Playwright..." -ForegroundColor Yellow
$pwCheck = python -c "import playwright; print('installed')" 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "  OK: Playwright installed" -ForegroundColor Green

    # Check Chromium
    $chromiumPath = python -c "from playwright._impl._driver import compute_driver_executable; import os; d=os.path.dirname(compute_driver_executable()); print(os.path.join(d, 'package', '.local-browsers'))" 2>&1
    Write-Host "  Browser cache: $chromiumPath" -ForegroundColor Gray
} else {
    Write-Host "  WARN: Playwright not installed" -ForegroundColor Yellow
    Write-Host "  Fix: pip install playwright && playwright install chromium" -ForegroundColor Yellow
}

# 4. Check session directory
Write-Host "[4/6] Checking session directory..." -ForegroundColor Yellow
$sessionPath = Join-Path $ProjectRoot "Secure\whatsapp_session"
if (Test-Path $sessionPath) {
    $files = (Get-ChildItem $sessionPath -Recurse | Measure-Object).Count
    Write-Host "  OK: Session dir exists ($files files)" -ForegroundColor Green
} else {
    Write-Host "  INFO: Session dir does not exist (will be created on first run)" -ForegroundColor Yellow
}

# 5. Check mcp_config.json
Write-Host "[5/6] Checking MCP config..." -ForegroundColor Yellow
$configPath = Join-Path $ScriptDir "mcp_config.json"
if (Test-Path $configPath) {
    try {
        $config = Get-Content $configPath -Raw | ConvertFrom-Json
        if ($config.mcpServers.whatsapp) {
            $cmd = $config.mcpServers.whatsapp.command
            $args = $config.mcpServers.whatsapp.args -join " "
            Write-Host "  OK: WhatsApp server configured ($cmd $args)" -ForegroundColor Green
        } else {
            Write-Host "  WARN: No whatsapp entry in mcpServers" -ForegroundColor Yellow
        }
    } catch {
        Write-Host "  FAIL: Invalid JSON in mcp_config.json" -ForegroundColor Red
    }
} else {
    Write-Host "  FAIL: mcp_config.json not found" -ForegroundColor Red
}

# 6. Check server script
Write-Host "[6/6] Checking server script..." -ForegroundColor Yellow
$serverPath = Join-Path $ScriptDir "whatsapp_fastmcp.py"
if (Test-Path $serverPath) {
    Write-Host "  OK: whatsapp_fastmcp.py exists" -ForegroundColor Green

    # Syntax check
    $syntaxCheck = python -c "import py_compile; py_compile.compile(r'$serverPath', doraise=True)" 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  OK: No syntax errors" -ForegroundColor Green
    } else {
        Write-Host "  FAIL: Syntax error in server script" -ForegroundColor Red
        Write-Host "  $syntaxCheck" -ForegroundColor Red
    }
} else {
    Write-Host "  FAIL: whatsapp_fastmcp.py not found" -ForegroundColor Red
}

# 7. Check session state file (backup)
Write-Host "[7/7] Checking session state file..." -ForegroundColor Yellow
$stateFile = Join-Path $sessionPath "session_state.json"
if (Test-Path $stateFile) {
    $size = (Get-Item $stateFile).Length
    Write-Host "  OK: session_state.json exists ($size bytes)" -ForegroundColor Green
    try {
        $state = Get-Content $stateFile -Raw | ConvertFrom-Json
        $cookieCount = ($state.cookies | Measure-Object).Count
        $originCount = ($state.origins | Measure-Object).Count
        Write-Host "  Cookies: $cookieCount, Origins: $originCount" -ForegroundColor Gray
    } catch {
        Write-Host "  WARN: Could not parse session_state.json" -ForegroundColor Yellow
    }
} else {
    Write-Host "  INFO: No session_state.json yet" -ForegroundColor Yellow
    Write-Host "  After scanning QR code, use save_session_now MCP tool" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host " Diagnostics Complete" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "New MCP tools available:" -ForegroundColor Green
Write-Host "  - debug_session: Full session diagnostics" -ForegroundColor White
Write-Host "  - save_session_now: Force-save session after QR scan" -ForegroundColor White
Write-Host "  - Logs/whatsapp_debug.log: Detailed debug logging" -ForegroundColor White
