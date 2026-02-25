# test_gmail_api.ps1
# Direct Gmail API test via Claude CLI
# Usage: powershell -ExecutionPolicy Bypass -File .claude\test_gmail_api.ps1

$ErrorActionPreference = 'Continue'
$RepoRoot  = Split-Path $PSScriptRoot -Parent
$LogDir    = Join-Path $RepoRoot "Logs"
$ResultFile = Join-Path $LogDir "gmail_test_result.json"
$LogFile    = Join-Path $LogDir "gmail_api_test.log"

function Write-Log {
    param([string]$Level, [string]$Msg)
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$ts] [$Level] $Msg"
    Write-Host $line
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
}

# Ensure Logs dir exists
if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir | Out-Null }

# Header
Add-Content -Path $LogFile -Value "" -Encoding UTF8
Write-Log "INFO" "=== Gmail API Direct Test ==="
Write-Log "INFO" "Timestamp: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Write-Log "INFO" "Result file: $ResultFile"

# Check Claude CLI is available
$claudeCmd = Get-Command claude -ErrorAction SilentlyContinue
if (-not $claudeCmd) {
    Write-Log "ERROR" "claude CLI not found in PATH"
    exit 1
}
Write-Log "INFO" "Claude CLI: $($claudeCmd.Source)"

# Build prompt - ask for JSON only, matching watcher format
$prompt = 'Use the gmail MCP tool to list my unread emails, maximum 10 results. ' +
          'Reply with ONLY valid JSON, no other text: ' +
          '{"messages":[{"id":"","from":"","subject":"","date":"","body":"","hasAttachments":false}]}'

Write-Log "INFO" "Running: claude -p <gmail-prompt>"
Write-Log "INFO" "This may take 10-30 seconds..."

$startTime = Get-Date
try {
    $rawOutput = (& claude -p $prompt 2>&1) | Out-String
    $elapsed = [int]((Get-Date) - $startTime).TotalSeconds
    $exitCode = $LASTEXITCODE
    Write-Log "INFO" "CLI exit code: $exitCode  elapsed: ${elapsed}s"
} catch {
    Write-Log "ERROR" "claude invocation failed: $($_.Exception.Message)"
    exit 1
}

# Save raw output for inspection
$rawFile = Join-Path $LogDir "gmail_test_raw.txt"
$rawOutput | Out-File -FilePath $rawFile -Encoding UTF8
Write-Log "INFO" "Raw output saved to: $rawFile"
Write-Log "INFO" "Raw output (first 300 chars): $($rawOutput.Trim().Substring(0,[Math]::Min(300,$rawOutput.Trim().Length)))"

# --- Diagnose response ---
$trimmed = $rawOutput.Trim()
$status  = "UNKNOWN"
$msgCount = 0
$firstMsg = $null
$errDetail = ""

# Plain-text negative check
if ($trimmed -match '(?i)^\s*No[\.\s,!]' -or
    $trimmed -match '(?i)^\s*There are no' -or
    $trimmed -match '(?i)^\s*You have no' -or
    $trimmed -match '(?i)^\s*No unread') {

    $status = "EMPTY_INBOX"
    Write-Log "INFO" "Response: plain-text negative (no unread emails)"
    Write-Log "RESULT" "Diagnosis: Gmail API scope OK, inbox has 0 unread messages"

} elseif ($exitCode -ne 0) {
    $status = "CLI_ERROR"
    $errDetail = $trimmed
    Write-Log "ERROR" "CLI returned non-zero exit: $exitCode"
    Write-Log "RESULT" "Diagnosis: Gmail MCP server issue - check credentials and MCP config"

} else {
    # Try to extract JSON
    $jsonStr = $trimmed
    if ($jsonStr -match '(?s)```(?:json)?\s*(\{.+?\})\s*```') {
        $jsonStr = $Matches[1].Trim()
    } elseif ($jsonStr -match '(?s)(\{[^{}]*"messages"[^{}]*(?:\{[^{}]*\}[^{}]*)*\})') {
        $jsonStr = $Matches[1].Trim()
    } elseif ($jsonStr -match '(?s)(\{.*\})') {
        $jsonStr = $Matches[1].Trim()
    }

    if ($jsonStr -notmatch '^\s*\{') {
        $status = "NO_JSON"
        $errDetail = $trimmed
        Write-Log "WARN" "No JSON found in response"
        Write-Log "RESULT" "Diagnosis: Claude CLI not using Gmail MCP - MCP server may not be configured"
    } else {
        try {
            $parsed = $jsonStr | ConvertFrom-Json
            $msgs = @($parsed.messages | Where-Object { $_ -and $_.id })
            $msgCount = $msgs.Count
            if ($msgCount -gt 0) { $firstMsg = $msgs[0] }
            $status = "SUCCESS"
            Write-Log "INFO" "JSON parsed OK. Messages found: $msgCount"
            if ($firstMsg) {
                Write-Log "INFO" "First message - from: $($firstMsg.from)  subject: $($firstMsg.subject)"
            }
            # Save JSON result
            $jsonStr | Out-File -FilePath $ResultFile -Encoding UTF8
            Write-Log "INFO" "JSON result saved to: $ResultFile"

            if ($msgCount -gt 0) {
                Write-Log "RESULT" "Diagnosis: Gmail API working. $msgCount unread email(s) found."
            } else {
                Write-Log "RESULT" "Diagnosis: Gmail API working. Inbox has 0 unread messages matching criteria."
            }
        } catch {
            $status = "JSON_PARSE_ERROR"
            $errDetail = $_.Exception.Message
            Write-Log "ERROR" "JSON parse failed: $errDetail"
            Write-Log "RESULT" "Diagnosis: Unexpected response format - watcher prompt may need adjustment"
        }
    }
}

# --- Watcher comparison ---
Write-Log "INFO" "--- Watcher Comparison ---"
switch ($status) {
    "EMPTY_INBOX"      { Write-Log "INFO" "If watcher shows 0 emails: CONSISTENT - inbox is empty" }
    "SUCCESS"          {
        if ($msgCount -gt 0) {
            Write-Log "INFO" "If watcher shows 0 emails: MISMATCH - watcher prompt/JSON extraction issue"
            Write-Log "INFO" "If watcher shows $msgCount emails: CONSISTENT - everything OK"
        } else {
            Write-Log "INFO" "If watcher shows 0 emails: CONSISTENT - inbox is empty"
        }
    }
    "CLI_ERROR"        { Write-Log "INFO" "Check: GMAIL_CLIENT_ID / GMAIL_CLIENT_SECRET / GMAIL_REFRESH_TOKEN in .env" }
    "NO_JSON"          { Write-Log "INFO" "Check: .mcp.json has gmail server configured; MCP credentials loaded" }
    "JSON_PARSE_ERROR" { Write-Log "INFO" "Check: Claude CLI version, MCP server response format" }
}

# --- Summary ---
$summary = [ordered]@{
    timestamp   = (Get-Date -Format "yyyy-MM-dd HH:mm:ss")
    status      = $status
    exitCode    = $exitCode
    elapsedSec  = $elapsed
    msgCount    = $msgCount
    firstFrom   = if ($firstMsg) { $firstMsg.from } else { $null }
    firstSubject = if ($firstMsg) { $firstMsg.subject } else { $null }
    errorDetail = $errDetail
    rawFile     = $rawFile
    resultFile  = $ResultFile
}

$summaryJson = $summary | ConvertTo-Json
Write-Log "INFO" "Summary JSON:"
$summaryJson -split "`n" | ForEach-Object { Write-Log "INFO" "  $_" }

$summaryFile = Join-Path $LogDir "gmail_test_summary.json"
$summaryJson | Out-File -FilePath $summaryFile -Encoding UTF8
Write-Log "INFO" "Summary saved to: $summaryFile"
Write-Log "INFO" "=== Test Complete: $status ==="
