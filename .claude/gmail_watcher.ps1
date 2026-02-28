# Gmail Watcher - Standalone Gmail Inbox Poller (PowerShell)
# Polls Gmail inbox every N minutes (from .claude/schedule_config.txt, default: 5)
# Creates email_*.md in Needs_Action/ for each new unread email
# Runs independently - can be used standalone or alongside the multi-watcher

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$WatchDir = Join-Path $ProjectRoot "Needs_Action"
$LogsDir = Join-Path $ProjectRoot "Logs"
$LogFile = Join-Path $LogsDir "actions.log"
$ClaudeDir = Join-Path $ProjectRoot ".claude"
$StateFile = Join-Path $ClaudeDir "watcher_state.txt"
$FilterFile = Join-Path $ClaudeDir "gmail_filters.txt"
$ScheduleFile = Join-Path $ClaudeDir "schedule_config.txt"

# Load .env file — strips surrounding quotes and trims whitespace from every value
$EnvFile = Join-Path $ProjectRoot ".env"
if (Test-Path $EnvFile) {
    foreach ($rawLine in Get-Content $EnvFile) {
        $envLine = $rawLine.Trim()
        if ($envLine -match "^#" -or [string]::IsNullOrEmpty($envLine)) { continue }
        $eqIdx = $envLine.IndexOf('=')
        if ($eqIdx -lt 1) { continue }
        $envKey = $envLine.Substring(0, $eqIdx).Trim()
        $envVal = $envLine.Substring($eqIdx + 1).Trim()
        # Strip surrounding double-quotes or single-quotes
        if ($envVal -match '^"(.*)"$' -or $envVal -match "^'(.*)'`$") { $envVal = $Matches[1] }
        [System.Environment]::SetEnvironmentVariable($envKey, $envVal, "Process")
    }
    Write-Host "[Config] .env loaded from $EnvFile" -ForegroundColor DarkGray
} else {
    Write-Host "[Config] No .env file found at $EnvFile" -ForegroundColor DarkGray
}

# Check if Gmail OAuth credentials are loaded and non-placeholder
function Get-GmailCredentialStatus {
    $id     = [System.Environment]::GetEnvironmentVariable("GMAIL_CLIENT_ID",     "Process")
    $secret = [System.Environment]::GetEnvironmentVariable("GMAIL_CLIENT_SECRET", "Process")
    $token  = [System.Environment]::GetEnvironmentVariable("GMAIL_REFRESH_TOKEN", "Process")
    $allSet = ($id -and $secret -and $token)
    $live   = $allSet -and
              ($id     -notmatch "^your-") -and
              ($secret -notmatch "^your-") -and
              ($token  -notmatch "^your-")
    $preview = if ($id) { $id.Substring(0, [Math]::Min(8, $id.Length)) + "..." } else { "(not set)" }
    return @{ Connected = $live; ClientId = $preview; HasSecret = [bool]$secret; HasToken = [bool]$token }
}

# Read poll interval from schedule config (default: 5 minutes = 300 seconds)
$PollInterval = 300
if (Test-Path $ScheduleFile) {
    $intervalLine = Get-Content $ScheduleFile | Where-Object { $_ -match "^gmail_poll_interval_minutes=" }
    if ($intervalLine) {
        $PollInterval = [int](($intervalLine -split "=")[1].Trim()) * 60
    }
}
$GmailPaused = $false

# ── Logging ───────────────────────────────────────────────────────────────────
function Log-Action {
    param(
        [string]$Action,
        [string]$File,
        [string]$Status,
        [string]$ExternalId = ""
    )
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = if ($ExternalId) { "$ts | $Action | $File | $Status | $ExternalId" } `
                             else { "$ts | $Action | $File | $Status" }
    $retries = 3
    for ($i = 1; $i -le $retries; $i++) {
        try { $line | Out-File -Append -FilePath $LogFile -Encoding UTF8; return }
        catch { if ($i -lt $retries) { Start-Sleep -Seconds 1 } }
    }
    Write-Host $line -ForegroundColor DarkGray
}

# ── Slug helper ───────────────────────────────────────────────────────────────
function Get-Slug {
    param([string]$Text)
    $s = $Text.ToLower() -replace '[^a-z0-9]', '_' -replace '_+', '_' -replace '^_|_$', ''
    if ($s.Length -gt 60) { $s = $s.Substring(0, 60) }
    return $s
}

# ── Filter check ──────────────────────────────────────────────────────────────
function Test-GmailFilter {
    param([string]$Sender)
    if (-not (Test-Path $FilterFile)) { return $false }
    foreach ($line in (Get-Content $FilterFile -ErrorAction SilentlyContinue)) {
        $line = $line.Trim()
        if ($line -match "^#" -or [string]::IsNullOrEmpty($line)) { continue }
        if ($line -match "^\*@(.+)$") {
            if ($Sender -match "@$([regex]::Escape($Matches[1]))$") { return $true }
        } elseif ($Sender -eq $line) { return $true }
    }
    return $false
}

# ── Duplicate detection ───────────────────────────────────────────────────────
function Test-Processed {
    param([string]$MsgId)
    $content = Get-Content $StateFile -Raw -ErrorAction SilentlyContinue
    return ($content -match [regex]::Escape("$MsgId|"))
}

function Add-Processed {
    param([string]$MsgId, [string]$Status, [string]$TargetFile)
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    "$MsgId|$ts|$Status|$TargetFile" | Out-File -Append -FilePath $StateFile -Encoding UTF8
}

# ── Create email task file ────────────────────────────────────────────────────
function New-EmailTaskFile {
    param(
        [string]$From,
        [string]$Subject,
        [string]$MsgDate,
        [string]$Body,
        [string]$Attachments
    )
    $slug = Get-Slug $Subject
    $filename = "email_${slug}.md"
    $filepath = Join-Path $WatchDir $filename
    if (Test-Path $filepath) {
        $filename = "email_${slug}_$(Get-Date -Format 'HHmmss').md"
        $filepath = Join-Path $WatchDir $filename
    }
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $content = @"
# Incoming Email

## Email Metadata
- **From**: $From
- **Subject**: $Subject
- **Date**: $MsgDate
- **Received by watcher**: $ts

## Body
$Body
"@
    if ($Attachments) {
        $content += @"

## Attachments (not downloaded)
$Attachments
"@
    }
    $content += @"

## Suggested Action
Use the gmail_email_handler skill to analyse this email, draft a reply, and submit it
to the approval_processor. Approved replies are sent via email_sender (Gmail MCP).
"@
    $content | Out-File -FilePath $filepath -Encoding UTF8
    return $filename
}

# ── Process one Gmail message through the full pipeline ───────────────────────
function Process-GmailMessage {
    param(
        [string]$MsgId,
        [string]$From,
        [string]$Subject,
        [string]$MsgDate,
        [string]$Body,
        [bool]$HasAttachments,
        [string]$AttachmentNames
    )
    if (Test-Processed $MsgId) { return }

    if (Test-GmailFilter $From) {
        Write-Host "  [Gmail] Filtered: $From - $Subject" -ForegroundColor Yellow
        Log-Action "FILTER" $From "SKIPPED"
        Add-Processed $MsgId "filtered" "n/a"
        return
    }

    $attachInfo = ""
    if ($HasAttachments -and $AttachmentNames) {
        $attachInfo = ($AttachmentNames -split ",") |
            ForEach-Object { "- $($_.Trim()) (not downloaded)" }
        $attachInfo = $attachInfo -join "`n"
    }

    $createdFile = New-EmailTaskFile -From $From -Subject $Subject `
                                     -MsgDate $MsgDate -Body $Body `
                                     -Attachments $attachInfo

    Write-Host "  [Gmail] New email -> $createdFile" -ForegroundColor Green
    Write-Host "    From: $From" -ForegroundColor Cyan
    Write-Host "    Subject: $Subject" -ForegroundColor Cyan

    Log-Action "DETECT" $createdFile "Gmail email converted to task" "msg_id:$MsgId"
    Add-Processed $MsgId "processed" $createdFile
    Log-Action "POLL" $createdFile "SUCCESS" "msg_id:$MsgId"
}

# ── Gmail auth error ──────────────────────────────────────────────────────────
function Handle-GmailAuthError {
    param([string]$ErrorType)
    Write-Host "  [Gmail] ERROR: $ErrorType" -ForegroundColor Red
    Write-Host "  [Gmail] Pausing Gmail polling. Check credentials in .env" -ForegroundColor Red
    Log-Action "POLL" "Gmail" "FAIL" "error:$ErrorType"
    Log-Action "ESCALATE" "Gmail" "NEEDS_HUMAN_REVIEW" "error:$ErrorType"
    $script:GmailPaused = $true
}

# ── Core poll function ────────────────────────────────────────────────────────
function Poll-Gmail {
    Log-Action "POLL" "Gmail" "Polling inbox"
    Write-Host "[Gmail] Polling inbox for unread messages..." -ForegroundColor Blue

    $creds = Get-GmailCredentialStatus
    if (-not $creds.Connected) {
        Write-Host "[Gmail] MCP server status: Awaiting credential setup" -ForegroundColor Yellow
        Write-Host "[Gmail] Set GMAIL_CLIENT_ID / GMAIL_CLIENT_SECRET / GMAIL_REFRESH_TOKEN in .env" -ForegroundColor Yellow
        Log-Action "POLL" "Gmail" "SKIPPED_NO_CREDENTIALS"
        return
    }

    # Credentials are loaded -- MCP server is ready
    Write-Host "[Gmail] MCP server status: Connected" -ForegroundColor Green
    Write-Host "[Gmail] Client ID: $($creds.ClientId)" -ForegroundColor DarkGreen

    # Call Gmail via Claude CLI — uses gmail_list_unread MCP tool
    $prompt = 'Use the gmail_list_unread MCP tool to list my unread emails, maximum 10 results. ' +
              'Reply with ONLY valid JSON, no other text: ' +
              '{"messages":[{"id":"","from":"","subject":"","date":"","body":"","hasAttachments":false,"attachmentNames":""}]}'

    Log-Action "POLL" "Gmail" "API_CALL_START" "client_id:$($creds.ClientId)"
    Write-Host "[Gmail] Calling gmail_list_unread MCP tool via Claude CLI..." -ForegroundColor Cyan

    try {
        $rawOutput = (& claude -p $prompt 2>&1) | Out-String
        $exitCode  = $LASTEXITCODE

        Write-Host "[Gmail] Response: $($rawOutput.Length) chars, exit_code=$exitCode" -ForegroundColor DarkGray

        if ($exitCode -ne 0) {
            Handle-GmailAuthError "CLI_EXIT_$exitCode"
            return
        }

        # Negative response: no messages
        $jsonStr = $rawOutput.Trim()
        if ($jsonStr -match '(?i)no unread|no emails|inbox is empty|0 unread') {
            Write-Host "[Gmail] No unread messages." -ForegroundColor DarkGreen
            Log-Action "POLL" "Gmail" "COMPLETE" "detected:0,filtered:0"
            return
        }

        # Extract JSON block
        if ($jsonStr -match '(?s)```(?:json)?\s*(\{.+?\})\s*```') { $jsonStr = $Matches[1].Trim() }
        elseif ($jsonStr -match '(?s)(\{.*\})') { $jsonStr = $Matches[1].Trim() }

        if ($jsonStr -notmatch '^\s*\{') {
            Write-Host "[Gmail] No JSON in response. Raw: $($jsonStr.Substring(0,[Math]::Min(120,$jsonStr.Length)))" -ForegroundColor Yellow
            Log-Action "POLL" "Gmail" "NO_JSON"
            return
        }

        $result = $jsonStr | ConvertFrom-Json
        if ($result.error) {
            Handle-GmailAuthError ([string]$result.error)
            return
        }

        $msgs = @($result.messages | Where-Object { $_ -and $_.id })
        Write-Host "[Gmail] $($msgs.Count) message(s) found." -ForegroundColor DarkGreen

        $detectedCount = 0; $filteredCount = 0
        foreach ($msg in $msgs) {
            if (Test-Processed $msg.id) { continue }
            if (Test-GmailFilter $msg.from) {
                $filteredCount++
                Add-Processed $msg.id "filtered" "n/a"
                Log-Action "FILTER" $msg.from "SKIPPED" "msg_id:$($msg.id)"
                continue
            }
            Process-GmailMessage -MsgId $msg.id -From $msg.from -Subject $msg.subject `
                -MsgDate $msg.date -Body $msg.body `
                -HasAttachments ([bool]$msg.hasAttachments) -AttachmentNames $msg.attachmentNames
            $detectedCount++
        }

        Write-Host "[Gmail] Poll complete: $detectedCount new, $filteredCount filtered" -ForegroundColor Green
        Log-Action "POLL" "Gmail" "COMPLETE" "detected:$detectedCount,filtered:$filteredCount,client_id:$($creds.ClientId)"

    } catch {
        $errText = $_.Exception.Message -replace "`n",' '
        Write-Host "[Gmail] Poll error: $errText" -ForegroundColor Red
        Log-Action "POLL" "Gmail" "ERROR" "err:$($errText.Substring(0,[Math]::Min(80,$errText.Length)))"
    }
}

# ── Initialise ────────────────────────────────────────────────────────────────
if (-not (Test-Path $StateFile)) {
    New-Item -ItemType File -Path $StateFile -Force | Out-Null
    Log-Action "INIT" "GmailWatcher" "State file created"
}

$PollMin = $PollInterval / 60
Write-Host "+============================================================+" -ForegroundColor Blue
Write-Host "|   Gmail Watcher (Standalone) - Silver Tier                |" -ForegroundColor Blue
Write-Host "|   Polls Gmail inbox every $PollMin minutes                         |" -ForegroundColor Blue
Write-Host "|   Creates email_*.md in Needs_Action/                     |" -ForegroundColor Blue
Write-Host "|   Filters via .claude/gmail_filters.txt                   |" -ForegroundColor Blue
Write-Host "+============================================================+" -ForegroundColor Blue
Write-Host ""
Write-Host ("Gmail watcher started at " + (Get-Date -Format "yyyy-MM-dd HH:mm:ss")) -ForegroundColor Green
Write-Host "Watch dir: $WatchDir" -ForegroundColor Yellow
Write-Host "Poll interval: $PollMin minutes" -ForegroundColor Yellow
Write-Host "Filters: $FilterFile" -ForegroundColor Yellow
Write-Host "Press Ctrl+C to stop" -ForegroundColor Yellow
Write-Host ""

Log-Action "START" "GmailWatcher" "Standalone Gmail watcher started (poll every $PollMin min)"

# --- Gmail credential status check at startup ---
$gmailStartup = Get-GmailCredentialStatus
if ($gmailStartup.Connected) {
    Write-Host "[Gmail] MCP server status: Connected (credentials loaded from .env)" -ForegroundColor Green
    Write-Host "[Gmail] Client ID: $($gmailStartup.ClientId)  Secret: set  Token: set" -ForegroundColor DarkGreen
    Log-Action "START" "Gmail" "CREDENTIALS_LOADED" "client_id:$($gmailStartup.ClientId)"
} else {
    Write-Host "[Gmail] MCP server status: Awaiting credential setup" -ForegroundColor Yellow
    Write-Host "[Gmail] Set GMAIL_CLIENT_ID / GMAIL_CLIENT_SECRET / GMAIL_REFRESH_TOKEN in .env" -ForegroundColor Yellow
    Log-Action "START" "Gmail" "NO_CREDENTIALS"
}
Write-Host ""

# Run first poll immediately, then loop on interval
try {
    while ($true) {
        if (-not $GmailPaused) {
            try { Poll-Gmail }
            catch { Write-Host "Poll error: $($_.Exception.Message)" -ForegroundColor Red }
        } else {
            Write-Host "[Gmail] Polling paused — resolve auth error to resume" -ForegroundColor Red
        }
        Write-Host "  Next poll in $PollMin minute(s)..." -ForegroundColor DarkGray
        Start-Sleep -Seconds $PollInterval
    }
}
catch {
    Write-Host "Gmail watcher stopped" -ForegroundColor Yellow
    Log-Action "STOP" "GmailWatcher" "User interrupted"
}
