# MCP Health Check Script - Silver Tier AI Employee
# Checks all configured MCP servers and reports status.
# Output: console + Logs/mcp_health.log
#
# Status labels (ASCII-safe for PS 5.1 compatibility):
#   [OK]   = server working / credentials configured
#   [WARN] = partial / session limited
#   [FAIL] = not configured / unreachable
#
# Usage:
#   powershell -File .claude\check_mcp_health.ps1
#   powershell -File .claude\check_mcp_health.ps1 -Json

param(
    [switch]$Json,    # Output results as JSON at the end
    [switch]$Silent   # Suppress colored console output (log-only)
)

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LogsDir     = Join-Path $ProjectRoot "Logs"
$HealthLog   = Join-Path $LogsDir "mcp_health.log"
$McpConfig   = Join-Path $PSScriptRoot "mcp_config.json"
$StateFile   = Join-Path $PSScriptRoot "watcher_state.txt"
$SessionFile = Join-Path (Join-Path $ProjectRoot "Secure") "whatsapp_session\session_state.json"

if (-not (Test-Path $LogsDir)) { New-Item -ItemType Directory -Path $LogsDir -Force | Out-Null }

# ---------------------------------------------------------------------------
# Logging helper
# ---------------------------------------------------------------------------
function Write-HealthLog {
    param([string]$Message)
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    "$ts | $Message" | Out-File -Append -FilePath $HealthLog -Encoding UTF8
}

# ---------------------------------------------------------------------------
# Console output helper (skipped in -Silent mode)
# ---------------------------------------------------------------------------
function Write-Status {
    param([string]$Label, [string]$Status, [string]$Detail, [System.ConsoleColor]$Color = "White")
    if (-not $Silent) {
        $prefix = switch ($Status) {
            "[OK]"   { "[OK]  " }
            "[WARN]" { "[WARN]" }
            "[FAIL]" { "[FAIL]" }
            default  { "[INFO]" }
        }
        $line = "  $prefix  $Label"
        if ($Detail) { $line += " -- $Detail" }
        Write-Host $line -ForegroundColor $Color
    }
}

# ---------------------------------------------------------------------------
# Load .env file (same logic as watcher.ps1)
# ---------------------------------------------------------------------------
$EnvFile = Join-Path $ProjectRoot ".env"
if (Test-Path $EnvFile) {
    foreach ($rawLine in Get-Content $EnvFile) {
        $envLine = $rawLine.Trim()
        if ($envLine -match "^#" -or [string]::IsNullOrEmpty($envLine)) { continue }
        $eqIdx = $envLine.IndexOf('=')
        if ($eqIdx -lt 1) { continue }
        $envKey = $envLine.Substring(0, $eqIdx).Trim()
        $envVal = $envLine.Substring($eqIdx + 1).Trim()
        if ($envVal -match '^"(.*)"$' -or $envVal -match "^'(.*)'`$") { $envVal = $Matches[1] }
        [System.Environment]::SetEnvironmentVariable($envKey, $envVal, "Process")
    }
}

# ---------------------------------------------------------------------------
# Helper: is a credential value real (non-empty, non-placeholder)?
# ---------------------------------------------------------------------------
function Test-Credential {
    param([string]$Value)
    if ([string]::IsNullOrWhiteSpace($Value)) { return $false }
    if ($Value -match "^your[_\-]") { return $false }
    if ($Value -match "^<.*>$")     { return $false }
    if ($Value.Length -lt 8)        { return $false }
    return $true
}

# ---------------------------------------------------------------------------
# Helper: check if a Python process is running a specific script
# ---------------------------------------------------------------------------
function Test-PythonProcess {
    param([string]$ScriptPattern)
    try {
        $procs = Get-WmiObject Win32_Process -Filter "Name='python.exe' OR Name='python3.exe'" `
                 -ErrorAction SilentlyContinue
        foreach ($p in $procs) {
            if ($p.CommandLine -and $p.CommandLine -match [regex]::Escape($ScriptPattern)) {
                return $true
            }
        }
    } catch { }
    return $false
}

# ---------------------------------------------------------------------------
# Helper: check if a Node/npx process is running with a specific pattern
# ---------------------------------------------------------------------------
function Test-NodeProcess {
    param([string]$Pattern)
    try {
        $procs = Get-WmiObject Win32_Process -Filter "Name='node.exe'" -ErrorAction SilentlyContinue
        foreach ($p in $procs) {
            if ($p.CommandLine -and $p.CommandLine -match $Pattern) { return $true }
        }
    } catch { }
    return $false
}

# ---------------------------------------------------------------------------
# Helper: count recent errors in a log for a given pattern (last 100 lines)
# ---------------------------------------------------------------------------
function Get-RecentErrors {
    param([string]$LogPath, [string]$Pattern)
    if (-not (Test-Path $LogPath)) { return 0 }
    $lines = Get-Content $LogPath -Tail 100 -ErrorAction SilentlyContinue
    return ($lines | Where-Object { $_ -match $Pattern -and $_ -match "FAIL|ERROR|ESCALATE" }).Count
}

# ---------------------------------------------------------------------------
# Read mcp_config.json to know which servers are configured
# ---------------------------------------------------------------------------
$configuredServers = @{}
if (Test-Path $McpConfig) {
    try {
        $cfg = Get-Content $McpConfig -Raw | ConvertFrom-Json
        foreach ($name in ($cfg.mcpServers | Get-Member -MemberType NoteProperty).Name) {
            $configuredServers[$name] = $cfg.mcpServers.$name
        }
    } catch {
        Write-Host "  [WARN] Could not parse mcp_config.json: $_" -ForegroundColor Yellow
    }
}

# ---------------------------------------------------------------------------
# Results accumulator
# ---------------------------------------------------------------------------
$results   = @{}
$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

if (-not $Silent) {
    Write-Host ""
    Write-Host "MCP Health Check -- $timestamp" -ForegroundColor Cyan
    Write-Host ("=" * 60) -ForegroundColor DarkGray
}
Write-HealthLog "=== MCP Health Check started ==="

# ===========================================================================
# 1. GMAIL MCP
# ===========================================================================
if (-not $Silent) { Write-Host "" ; Write-Host "Gmail MCP:" -ForegroundColor White }

$gmailId      = [System.Environment]::GetEnvironmentVariable("GMAIL_CLIENT_ID",     "Process")
$gmailSecret  = [System.Environment]::GetEnvironmentVariable("GMAIL_CLIENT_SECRET", "Process")
$gmailToken   = [System.Environment]::GetEnvironmentVariable("GMAIL_REFRESH_TOKEN", "Process")

$gmailCredsOk = (Test-Credential $gmailId) -and (Test-Credential $gmailSecret) -and (Test-Credential $gmailToken)
$gmailProcess = Test-NodeProcess "gmail"
$gmailErrors  = Get-RecentErrors (Join-Path $LogsDir "actions.log") "Gmail"

$gmailIdPreview = if ($gmailId) { $gmailId.Substring(0, [Math]::Min(8, $gmailId.Length)) + "..." } else { "(not set)" }

if ($gmailCredsOk) {
    $gmailStatus = "[OK]"
    $gmailDetail = "credentials configured (client_id: $gmailIdPreview)"
    if ($gmailProcess) { $gmailDetail += ", process running" } else { $gmailDetail += ", process not detected (normal if not yet started)" }
    Write-Status "Gmail (send/receive)" $gmailStatus $gmailDetail "Green"
    Write-HealthLog "Gmail | $gmailStatus | $gmailDetail"
} else {
    $missing = @()
    if (-not (Test-Credential $gmailId))     { $missing += "GMAIL_CLIENT_ID" }
    if (-not (Test-Credential $gmailSecret)) { $missing += "GMAIL_CLIENT_SECRET" }
    if (-not (Test-Credential $gmailToken))  { $missing += "GMAIL_REFRESH_TOKEN" }
    $gmailStatus = "[FAIL]"
    $gmailDetail = "Missing/placeholder credentials: $($missing -join ', '). Set in .env"
    Write-Status "Gmail (send/receive)" $gmailStatus $gmailDetail "Red"
    Write-HealthLog "Gmail | $gmailStatus | $gmailDetail"
}

if ($gmailErrors -gt 0) {
    Write-Status "  Gmail recent errors" "[WARN]" "$gmailErrors error(s) in last 100 log lines" "Yellow"
    Write-HealthLog "Gmail | [WARN] | $gmailErrors recent errors in actions.log"
}
$results["gmail"] = if ($gmailCredsOk) { "connected" } else { "not configured" }

# ===========================================================================
# 2. LINKEDIN MCP
# ===========================================================================
if (-not $Silent) { Write-Host "" ; Write-Host "LinkedIn MCP:" -ForegroundColor White }

$liId      = [System.Environment]::GetEnvironmentVariable("LINKEDIN_CLIENT_ID",     "Process")
$liSecret  = [System.Environment]::GetEnvironmentVariable("LINKEDIN_CLIENT_SECRET", "Process")
$liToken   = [System.Environment]::GetEnvironmentVariable("LINKEDIN_ACCESS_TOKEN",  "Process")

$liCredsOk = (Test-Credential $liId) -and (Test-Credential $liSecret) -and (Test-Credential $liToken)
$liProcess = Test-PythonProcess "linkedin"
$liErrors  = Get-RecentErrors (Join-Path $LogsDir "actions.log") "LinkedIn"

if ($liCredsOk) {
    $liStatus = "[OK]"
    $liDetail = "credentials configured"
    if ($liProcess) { $liDetail += ", process running" } else { $liDetail += ", process not detected (normal if not yet started)" }
    Write-Status "LinkedIn (post)" $liStatus $liDetail "Green"
    Write-HealthLog "LinkedIn | $liStatus | $liDetail"
} else {
    $missing = @()
    if (-not (Test-Credential $liId))     { $missing += "LINKEDIN_CLIENT_ID" }
    if (-not (Test-Credential $liSecret)) { $missing += "LINKEDIN_CLIENT_SECRET" }
    if (-not (Test-Credential $liToken))  { $missing += "LINKEDIN_ACCESS_TOKEN" }
    $liStatus = "[FAIL]"
    $liDetail = "Missing/placeholder credentials: $($missing -join ', '). Set in .env"
    Write-Status "LinkedIn (post)" $liStatus $liDetail "Red"
    Write-HealthLog "LinkedIn | $liStatus | $liDetail"
}

if ($liErrors -gt 0) {
    Write-Status "  LinkedIn recent errors" "[WARN]" "$liErrors error(s) in last 100 log lines" "Yellow"
    Write-HealthLog "LinkedIn | [WARN] | $liErrors recent errors in actions.log"
}
$results["linkedin"] = if ($liCredsOk) { "connected" } else { "not configured" }

# ===========================================================================
# 3. WHATSAPP MCP
# ===========================================================================
if (-not $Silent) { Write-Host "" ; Write-Host "WhatsApp MCP:" -ForegroundColor White }

$waProcess = Test-PythonProcess "whatsapp_fastmcp"
$waStatus  = "[FAIL]"
$waDetail  = "session file not found"
$waCookieCount = 0

if (Test-Path $SessionFile) {
    $fileSize = (Get-Item $SessionFile).Length
    if ($fileSize -lt 100) {
        $waStatus = "[FAIL]"
        $waDetail = "session file too small ($fileSize bytes) -- run setup_whatsapp.ps1"
    } else {
        try {
            $sessionData = Get-Content $SessionFile -Raw | ConvertFrom-Json
            $waCookies = $sessionData.cookies | Where-Object { $_.domain -match "whatsapp" }
            $waCookieCount = if ($waCookies) { @($waCookies).Count } else { 0 }
            $fileAgeH = [math]::Round(((Get-Date) - (Get-Item $SessionFile).LastWriteTime).TotalHours, 1)

            if ($waCookieCount -ge 3) {
                $waStatus = "[OK]"
                $waDetail = "session active ($waCookieCount WhatsApp cookies, ${fileAgeH}h old)"
                if ($waProcess) { $waDetail += ", MCP process running" }
            } elseif ($waCookieCount -ge 1) {
                $waStatus = "[WARN]"
                $waDetail = "partial session ($waCookieCount WhatsApp cookies, need >=3) -- rescan QR"
            } else {
                $waStatus = "[FAIL]"
                $waDetail = "no WhatsApp cookies in session -- run setup_whatsapp.ps1 and scan QR"
            }
        } catch {
            $waStatus = "[FAIL]"
            $waDetail = "session file invalid JSON: $_"
        }
    }
} else {
    $waDetail = "session file not found at Secure/whatsapp_session/session_state.json -- run setup_whatsapp.ps1"
}

if (-not $waProcess -and $waStatus -eq "[OK]") {
    # Session is valid but process not detected -- not an error (Claude manages the process)
    $waDetail += " (MCP process not detected -- will start on next tool call)"
}

$waColor = switch ($waStatus) { "[OK]" { "Green" } "[WARN]" { "Yellow" } default { "Red" } }
Write-Status "WhatsApp (session/messages)" $waStatus $waDetail $waColor
Write-HealthLog "WhatsApp | $waStatus | $waDetail"

$waErrors = Get-RecentErrors (Join-Path $LogsDir "actions.log") "WhatsApp"
if ($waErrors -gt 0) {
    Write-Status "  WhatsApp recent errors" "[WARN]" "$waErrors error(s) in last 100 log lines" "Yellow"
    Write-HealthLog "WhatsApp | [WARN] | $waErrors recent errors in actions.log"
}

$results["whatsapp"] = switch ($waStatus) {
    "[OK]"   { if ($waProcess) { "connected" } else { "session ok (process not running)" } }
    "[WARN]" { "partial ($waCookieCount cookies)" }
    default  { "no session" }
}

# ===========================================================================
# 4. FILESYSTEM MCP (built-in Claude Code capability)
# ===========================================================================
if (-not $Silent) { Write-Host "" ; Write-Host "Filesystem MCP:" -ForegroundColor White }

$fsStatus  = "[OK]"
$fsIssues  = @()
$fsFolders = @("Needs_Action", "Plans", "Done", "Logs", "Pending_Approval")

foreach ($folder in $fsFolders) {
    $path = Join-Path $ProjectRoot $folder
    if (-not (Test-Path $path)) {
        $fsIssues += "$folder (missing)"
    } else {
        # Try to list contents to verify access
        try {
            $null = Get-ChildItem -Path $path -ErrorAction Stop
        } catch {
            $fsIssues += "$folder (access denied: $_)"
        }
    }
}

if ($fsIssues.Count -gt 0) {
    $fsStatus = "[WARN]"
    $fsDetail = "Issues: $($fsIssues -join '; ')"
    Write-Status "Filesystem (vault folders)" $fsStatus $fsDetail "Yellow"
    Write-HealthLog "Filesystem | $fsStatus | $fsDetail"
} else {
    $fsDetail = "$($fsFolders.Count) vault folders accessible ($(($fsFolders | ForEach-Object { $_ }) -join ', '))"
    Write-Status "Filesystem (vault folders)" $fsStatus $fsDetail "Green"
    Write-HealthLog "Filesystem | $fsStatus | $fsDetail"
}

# Check state file
if (Test-Path $StateFile) {
    $stateLines = (Get-Content $StateFile -ErrorAction SilentlyContinue | Measure-Object -Line).Lines
    Write-Status "  State file" "[OK]" "watcher_state.txt: $stateLines lines" "DarkGreen"
    Write-HealthLog "Filesystem | [OK] | watcher_state.txt: $stateLines lines"
} else {
    Write-Status "  State file" "[WARN]" "watcher_state.txt not found (will be created on first watcher run)" "Yellow"
    Write-HealthLog "Filesystem | [WARN] | watcher_state.txt not found"
}

$results["filesystem"] = if ($fsIssues.Count -eq 0) { "ok" } else { "issues: $($fsIssues -join '; ')" }

# ===========================================================================
# 5. OVERALL SUMMARY
# ===========================================================================
$okCount   = ($results.Values | Where-Object { $_ -match "^(connected|ok|session ok)" }).Count
$warnCount = ($results.Values | Where-Object { $_ -match "^partial" }).Count
$failCount = ($results.Values | Where-Object { $_ -match "^(not configured|no session|issues)" }).Count

if (-not $Silent) {
    Write-Host ""
    Write-Host ("=" * 60) -ForegroundColor DarkGray
    Write-Host "Summary: $okCount OK  $warnCount WARN  $failCount FAIL" -ForegroundColor Cyan
    if ($failCount -gt 0) {
        Write-Host ""
        Write-Host "  Action required:" -ForegroundColor Yellow
        foreach ($srv in $results.Keys) {
            if ($results[$srv] -match "^(not configured|no session|issues)") {
                Write-Host "    $srv : $($results[$srv])" -ForegroundColor Red
            }
        }
    }
    Write-Host ""
    Write-Host "Full log: $HealthLog" -ForegroundColor DarkGray
    Write-Host ""
}

Write-HealthLog "SUMMARY: ok=$okCount, warn=$warnCount, fail=$failCount"
Write-HealthLog "=== MCP Health Check complete ==="

# ---------------------------------------------------------------------------
# JSON output (if -Json flag)
# ---------------------------------------------------------------------------
if ($Json) {
    $jsonResult = [ordered]@{
        timestamp = $timestamp
        summary   = @{ ok = $okCount; warn = $warnCount; fail = $failCount }
        servers   = $results
    }
    $jsonResult | ConvertTo-Json -Depth 3
}
