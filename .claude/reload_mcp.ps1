# reload_mcp.ps1 -- Force MCP configuration reload for Claude Code
# Run this script OUTSIDE Claude Code (e.g. from a plain PowerShell window)
# when MCP servers are configured in .mcp.json but not showing as loaded.

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$McpJsonPath = Join-Path $ProjectRoot ".mcp.json"
$McpCacheDir = Join-Path $env:APPDATA "Claude"

Write-Host "+----------------------------------------------------------+" -ForegroundColor Cyan
Write-Host "|  MCP Reload Utility  --  Silver Tier AI Employee         |" -ForegroundColor Cyan
Write-Host "+----------------------------------------------------------+" -ForegroundColor Cyan
Write-Host ""

# --- Step 1: Verify .mcp.json exists and is valid JSON ---
Write-Host "[1/4] Checking .mcp.json..." -ForegroundColor Yellow
if (-not (Test-Path $McpJsonPath)) {
    Write-Host "  ERROR: .mcp.json not found at $McpJsonPath" -ForegroundColor Red
    Write-Host "  Create it at the project root before running this script." -ForegroundColor Red
    exit 1
}
try {
    $mcpConfig = Get-Content $McpJsonPath -Raw | ConvertFrom-Json
    $serverNames = @($mcpConfig.mcpServers.PSObject.Properties.Name)
    Write-Host "  OK: .mcp.json found at $McpJsonPath" -ForegroundColor Green
    Write-Host "  Configured servers ($($serverNames.Count)): $($serverNames -join ', ')" -ForegroundColor Green
} catch {
    Write-Host "  ERROR: .mcp.json is not valid JSON -- $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

# --- Step 2: Stop running Claude Code processes ---
Write-Host ""
Write-Host "[2/4] Stopping Claude Code processes..." -ForegroundColor Yellow
$claudeProcs = Get-Process -Name "claude*" -ErrorAction SilentlyContinue
if ($claudeProcs) {
    $claudeProcs | ForEach-Object {
        Write-Host "  Stopping PID $($_.Id): $($_.ProcessName)" -ForegroundColor DarkYellow
        Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 2
    Write-Host "  Stopped $($claudeProcs.Count) process(es)." -ForegroundColor Green
} else {
    Write-Host "  No running Claude Code processes found." -ForegroundColor DarkGray
}

# --- Step 3: Clear MCP cache ---
Write-Host ""
Write-Host "[3/4] Clearing MCP cache..." -ForegroundColor Yellow
$mcpCachePaths = @(
    (Join-Path $env:APPDATA "Claude\mcp-cache"),
    (Join-Path $env:LOCALAPPDATA "Claude\mcp-cache"),
    (Join-Path $env:TEMP "claude-mcp-cache")
)
$cleared = $false
foreach ($cachePath in $mcpCachePaths) {
    if (Test-Path $cachePath) {
        try {
            Remove-Item -Path $cachePath -Recurse -Force
            Write-Host "  Cleared: $cachePath" -ForegroundColor Green
            $cleared = $true
        } catch {
            Write-Host "  Could not clear $cachePath -- $($_.Exception.Message)" -ForegroundColor Yellow
        }
    }
}
if (-not $cleared) {
    Write-Host "  No MCP cache directories found (normal if first run)." -ForegroundColor DarkGray
}

# --- Step 4: Verify servers and show next steps ---
Write-Host ""
Write-Host "[4/4] Server verification summary:" -ForegroundColor Yellow
foreach ($name in $serverNames) {
    $srv = $mcpConfig.mcpServers.$name
    $cmd = if ($srv.command) { $srv.command } else { "(no command)" }
    $args = if ($srv.args) { $srv.args -join " " } else { "" }

    # Check credential placeholders for known servers
    $credNote = ""
    if ($name -eq "gmail") {
        $envVars = @("GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN")
        $missingCreds = @()
        foreach ($var in $envVars) {
            $val = [System.Environment]::GetEnvironmentVariable($var, "Process")
            if (-not $val -or $val -match "^your-|^\$\{") { $missingCreds += $var }
        }
        if ($missingCreds.Count -gt 0) {
            $credNote = " [credentials missing: $($missingCreds -join ', ')]"
        } else {
            $credNote = " [credentials OK]"
        }
    } elseif ($name -eq "whatsapp") {
        $sessionFile = Join-Path $ProjectRoot "Secure\whatsapp_session\session_state.json"
        if (Test-Path $sessionFile) {
            $credNote = " [session file found]"
        } else {
            $credNote = " [no session -- run setup_whatsapp.ps1]"
        }
    }

    Write-Host "  $name`: $cmd $args$credNote" -ForegroundColor Cyan
}

Write-Host ""
Write-Host "+----------------------------------------------------------+" -ForegroundColor Cyan
Write-Host "  Next steps to complete MCP reload:" -ForegroundColor White
Write-Host "  1. Open a new Claude Code session in this project folder" -ForegroundColor White
Write-Host "     > cd $ProjectRoot && claude" -ForegroundColor DarkCyan
Write-Host "  2. Run: /mcp  (to list loaded MCP servers)" -ForegroundColor White
Write-Host "  3. If gmail still missing, verify .env has real credentials:" -ForegroundColor White
Write-Host "     GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN" -ForegroundColor DarkCyan
Write-Host "  4. Run: mcp_status  (WhatsApp MCP tool to confirm all servers)" -ForegroundColor White
Write-Host "+----------------------------------------------------------+" -ForegroundColor Cyan
