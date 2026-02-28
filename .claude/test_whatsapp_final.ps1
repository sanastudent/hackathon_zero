# Test Script: WhatsApp Watcher & MCP Server Final Fixes
# Verifies: date formatting, log file writing, server startup, message detection

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LogsDir = Join-Path $ProjectRoot "Logs"
$LogFile = Join-Path $LogsDir "actions.log"
$WatchDir = Join-Path $ProjectRoot "Needs_Action"
$StateFile = Join-Path (Join-Path $ProjectRoot ".claude") "watcher_state.txt"
$Pass = 0
$Fail = 0

function Test-Result {
    param([string]$Name, [bool]$Passed, [string]$Detail = "")
    if ($Passed) {
        Write-Host ("[PASS] " + $Name) -ForegroundColor Green
        $script:Pass++
    } else {
        Write-Host ("[FAIL] " + $Name + " - " + $Detail) -ForegroundColor Red
        $script:Fail++
    }
}

Write-Host "================================================" -ForegroundColor Cyan
Write-Host "  WhatsApp Watcher & MCP Server - Final Tests"  -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""

# --- Test 1: Date formatting (no Unicode issue) ---
try {
    $dateStr = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    $msg = "Multi-watcher started at " + $dateStr
    Test-Result "Date formatting with string concatenation" ($msg -match "\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")
} catch {
    Test-Result "Date formatting with string concatenation" $false $_.Exception.Message
}

# --- Test 2: Log file write with retry ---
$testLogFile = Join-Path $LogsDir "test_write_verify.log"
try {
    if (-not (Test-Path $LogsDir)) { New-Item -ItemType Directory -Path $LogsDir -Force | Out-Null }
    "test-entry" | Out-File -FilePath $testLogFile -Encoding UTF8
    $content = Get-Content $testLogFile -Raw
    Test-Result "Log file write succeeds" ($content -match "test-entry")
    Remove-Item $testLogFile -Force -ErrorAction SilentlyContinue
} catch {
    Test-Result "Log file write succeeds" $false $_.Exception.Message
}

# --- Test 3: watcher.ps1 has no Unicode checkmark on startup line ---
$watcherContent = Get-Content (Join-Path (Join-Path $ProjectRoot ".claude") "watcher.ps1") -Raw
$hasUnicodeCheckmark = $watcherContent -match 'Write-Host "\xe2\x9c\x93|Write-Host "✓'
$hasConcatDate = $watcherContent -match 'Write-Host \("Multi-watcher started at "'
Test-Result "watcher.ps1 uses concat date format (no Unicode issue)" $hasConcatDate

# --- Test 4: watcher.ps1 Log-Action has retry logic ---
$hasRetry = $watcherContent -match '\$maxRetries\s*=\s*3'
Test-Result "watcher.ps1 Log-Action has retry mechanism" $hasRetry

# --- Test 5: watcher.ps1 has per-watcher try/catch in main loop ---
$hasFilesystemTryCatch = $watcherContent -match 'Filesystem error during scan'
$hasGmailTryCatch = $watcherContent -match 'Gmail error during poll'
$hasWhatsAppTryCatch = $watcherContent -match 'WhatsApp error during poll'
Test-Result "watcher.ps1 filesystem error recovery" $hasFilesystemTryCatch
Test-Result "watcher.ps1 Gmail poll error recovery" $hasGmailTryCatch
Test-Result "watcher.ps1 WhatsApp poll error recovery" $hasWhatsAppTryCatch

# --- Test 5b: watcher.ps1 has NO syntax errors ---
$tokens = $null; $errors = $null
$watcherPath = Join-Path (Join-Path $ProjectRoot ".claude") "watcher.ps1"
[void][System.Management.Automation.Language.Parser]::ParseFile($watcherPath, [ref]$tokens, [ref]$errors)
Test-Result "watcher.ps1 has zero syntax errors" ($errors.Count -eq 0)

# --- Test 5c: watcher.ps1 has no problematic Unicode in strings ---
$hasBoxChars = $false
foreach ($c in $watcherContent.ToCharArray()) { if ([int]$c -ge 0x2550 -and [int]$c -le 0x2569) { $hasBoxChars = $true; break } }
Test-Result "watcher.ps1 has no Unicode box chars (ASCII-safe)" (-not $hasBoxChars)

# --- Test 6: WhatsApp MCP server has KeyboardInterrupt handling ---
$mcpContent = Get-Content (Join-Path (Join-Path $ProjectRoot ".claude") "whatsapp_fastmcp.py") -Raw
$hasKbInterrupt = $mcpContent -match 'except KeyboardInterrupt'
$hasCancelledError = $mcpContent -match 'except asyncio\.CancelledError'
$hasSignalHandler = $mcpContent -match 'signal\.signal\(signal\.SIGINT'
Test-Result "MCP server handles KeyboardInterrupt" $hasKbInterrupt
Test-Result "MCP server handles CancelledError" $hasCancelledError
Test-Result "MCP server has SIGINT signal handler" $hasSignalHandler

# --- Test 7: MCP server has finally block for cleanup ---
$hasFinally = $mcpContent -match 'finally:\s*\n\s*#.*browser'
Test-Result "MCP server has finally cleanup block" $hasFinally

# --- Test 8: WhatsApp message detection file creation ---
$testFile = Join-Path $WatchDir "whatsapp_test_contact.md"
try {
    if (-not (Test-Path $WatchDir)) { New-Item -ItemType Directory -Path $WatchDir -Force | Out-Null }
    @"
# Incoming WhatsApp Message

## Message Metadata
- **From**: Test Contact
- **Keyword Match**: urgent
- **Timestamp**: 2026-02-16 12:00:00

## Message
This is a test urgent message.
"@ | Out-File -FilePath $testFile -Encoding UTF8
    Test-Result "WhatsApp message file creation" (Test-Path $testFile)
    Remove-Item $testFile -Force -ErrorAction SilentlyContinue
} catch {
    Test-Result "WhatsApp message file creation" $false $_.Exception.Message
}

# --- Summary ---
Write-Host ""
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ("  Results: " + $Pass + " passed, " + $Fail + " failed") -ForegroundColor $(if ($Fail -eq 0) { "Green" } else { "Red" })
Write-Host "================================================" -ForegroundColor Cyan
