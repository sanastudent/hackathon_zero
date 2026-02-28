# Filesystem Watcher for Silver Tier (PowerShell)
# Monitors Needs_Action/ folder for new tasks
# Supports: email_*.md, task_*.md, linkedin_*.md file types

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$WatchDir = Join-Path $ProjectRoot "Needs_Action"
$PlansDir = Join-Path $ProjectRoot "Plans"
$LogsDir = Join-Path $ProjectRoot "Logs"
$LogFile = Join-Path $LogsDir "actions.log"
$ClaudeDir = Join-Path $ProjectRoot ".claude"
$StateFile = Join-Path $ClaudeDir "watcher_state.txt"
$FilterFile = Join-Path $ClaudeDir "gmail_filters.txt"
$ScheduleFile = Join-Path $ClaudeDir "schedule_config.txt"

# Load .env file -- strips surrounding quotes and trims whitespace from every value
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

# Read Gmail poll interval from schedule config (default: 5 minutes = 300 seconds)
$GmailPollInterval = 300
if (Test-Path $ScheduleFile) {
    $intervalLine = Get-Content $ScheduleFile | Where-Object { $_ -match "^gmail_poll_interval_minutes=" }
    if ($intervalLine) {
        $intervalMin = ($intervalLine -split "=")[1].Trim()
        $GmailPollInterval = [int]$intervalMin * 60
    }
}
$GmailPaused = $false
$WhatsAppPaused = $false
$WhatsAppPollInterval = 300  # Default: 5 minutes

# Poll-time and session-age tracking (used to detect stuck sessions + log last_poll)
$script:LastWhatsAppPollTime  = $null
$script:LastGmailPollTime     = $null
$script:LastWaSessionMtime    = $null

# Logging function (supports optional ExternalId for 5th column)
# Includes retry mechanism for file locking issues
function Log-Action {
    param(
        [string]$Action,
        [string]$File,
        [string]$Status,
        [string]$ExternalId = ""
    )
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    if ($ExternalId) {
        $logLine = "$timestamp | $Action | $File | $Status | $ExternalId"
    } else {
        $logLine = "$timestamp | $Action | $File | $Status"
    }
    $maxRetries = 3
    $retryDelay = 1
    for ($i = 1; $i -le $maxRetries; $i++) {
        try {
            $logLine | Out-File -Append -FilePath $LogFile -Encoding UTF8
            return
        } catch {
            if ($i -lt $maxRetries) {
                Start-Sleep -Seconds $retryDelay
            }
        }
    }
    # All retries failed - write to console only (silent fallback)
    Write-Host $logLine -ForegroundColor DarkGray
}

# Generate URL-safe slug from subject line
function Get-Slug {
    param([string]$Text)
    $slug = $Text.ToLower() -replace '[^a-z0-9]', '_' -replace '_+', '_' -replace '^_|_$', ''
    if ($slug.Length -gt 60) { $slug = $slug.Substring(0, 60) }
    return $slug
}

# Check if an email address matches the filter list
function Test-GmailFilter {
    param([string]$Sender)
    if (-not (Test-Path $FilterFile)) { return $false }
    $lines = Get-Content $FilterFile -ErrorAction SilentlyContinue
    foreach ($line in $lines) {
        $line = $line.Trim()
        if ($line -match "^#" -or [string]::IsNullOrEmpty($line)) { continue }
        # Domain wildcard: *@domain.com
        if ($line -match "^\*@(.+)$") {
            $domain = $Matches[1]
            if ($Sender -match "@$([regex]::Escape($domain))$") { return $true }
        }
        # Exact match
        elseif ($Sender -eq $line) { return $true }
    }
    return $false
}

# Check if a Gmail message ID has been processed
function Test-GmailProcessed {
    param([string]$MsgId)
    $content = Get-Content $StateFile -Raw -ErrorAction SilentlyContinue
    return ($content -match [regex]::Escape("$MsgId|"))
}

# Record a processed Gmail message in the state file
function Add-GmailProcessed {
    param([string]$MsgId, [string]$Status, [string]$TargetFile)
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    "$MsgId|$timestamp|$Status|$TargetFile" | Out-File -Append -FilePath $StateFile -Encoding UTF8
}

# Create an email task file from Gmail message data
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
    # Avoid collisions
    if (Test-Path $filepath) {
        $filename = "email_${slug}_$(Get-Date -Format 'HHmmss').md"
        $filepath = Join-Path $WatchDir $filename
    }
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $content = @"
# Incoming Email

## Email Metadata
- **From**: $From
- **Subject**: $Subject
- **Date**: $MsgDate
- **Received by watcher**: $timestamp

## Body
$Body
"@
    if ($Attachments) {
        $content += @"

## Attachments (not downloaded)
$Attachments
"@
    }
    $content | Out-File -FilePath $filepath -Encoding UTF8
    return $filename
}

# Gmail polling function
if (-not (Get-Variable -Name GmailPollCount -Scope Script -ErrorAction SilentlyContinue)) {
    $script:GmailPollCount = 0
}

function Poll-Gmail {
    $pollNow  = Get-Date
    $pollStart = $pollNow
    $script:GmailPollCount++
    $script:LastGmailPollTime = $pollNow

    # [DEBUG] Poll header
    $sinceMsg = if ($script:GmailPollCount -gt 1) { "  (attempt #$($script:GmailPollCount))" } else { "  (first poll this session)" }
    Log-Action "POLL" "Gmail" "Polling inbox" "attempt:$($script:GmailPollCount),ts:$($pollNow.ToString('yyyy-MM-dd HH:mm:ss'))"
    Write-Host "[Gmail] Polling inbox for unread messages... ($($pollNow.ToString('HH:mm:ss'))$sinceMsg)" -ForegroundColor Blue

    # [DEBUG] Credential status
    $creds = Get-GmailCredentialStatus
    Write-Host "[Gmail][DEBUG] Credentials: client_id=$($creds.ClientId) secret=$($creds.HasSecret) token=$($creds.HasToken) connected=$($creds.Connected)" -ForegroundColor DarkGray

    if (-not $creds.Connected) {
        Write-Host "[Gmail] MCP server status: Awaiting credential setup" -ForegroundColor Yellow
        Write-Host "[Gmail] Set GMAIL_CLIENT_ID / GMAIL_CLIENT_SECRET / GMAIL_REFRESH_TOKEN in .env" -ForegroundColor Yellow
        Log-Action "POLL" "Gmail" "SKIPPED_NO_CREDENTIALS"
        return
    }

    # [DEBUG] Active filter count
    $activeFilters = @()
    if (Test-Path $script:FilterFile) {
        $activeFilters = @(Get-Content $script:FilterFile | Where-Object { $_ -and $_ -notmatch "^#" -and $_.Trim() -ne "" })
    }
    Write-Host "[Gmail][DEBUG] Active filters: $($activeFilters.Count) entries" -ForegroundColor DarkGray

    # Credentials are loaded -- MCP server is ready
    Write-Host "[Gmail] MCP server status: Connected" -ForegroundColor Green
    Write-Host "[Gmail] Client ID: $($creds.ClientId)" -ForegroundColor DarkGreen

    # Call Gmail via Claude CLI with structured JSON response
    $prompt = 'Use the gmail MCP tool to list my unread emails, maximum 10 results. ' +
              'Reply with ONLY valid JSON, no other text: ' +
              '{"messages":[{"id":"","from":"","subject":"","date":"","body":"","hasAttachments":false,"attachmentNames":""}]}'

    # [DEBUG] Log prompt summary (first 100 chars)
    Write-Host "[Gmail][DEBUG] Query: $($prompt.Substring(0,100))..." -ForegroundColor DarkGray
    Log-Action "POLL" "Gmail" "API_CALL_START" "attempt:$($script:GmailPollCount),client_id:$($creds.ClientId)"
    Write-Host "[Gmail] Calling gmail tool via Claude CLI..." -ForegroundColor Cyan

    try {
        $rawOutput = (& claude -p $prompt 2>&1) | Out-String
        $exitCode  = $LASTEXITCODE

        # [DEBUG] Raw response size
        Write-Host "[Gmail][DEBUG] Raw response: $($rawOutput.Length) chars, exit_code=$exitCode" -ForegroundColor DarkGray
        $rawPreview = $rawOutput.Trim().Substring(0,[Math]::Min(120,$rawOutput.Trim().Length))
        Write-Host "[Gmail][DEBUG] Raw preview: $rawPreview" -ForegroundColor DarkGray

        if ($exitCode -ne 0) {
            Handle-GmailAuthError "CLI_EXIT_$exitCode"
            return
        }

        # Extract JSON -- strip markdown fences or surrounding prose if present
        $jsonStr = $rawOutput.Trim()
        $extractPath = "none"

        # Fallback: plain-text negative responses mean no unread messages
        if ($jsonStr -match '(?i)^\s*No[\.\s,!]' -or
            $jsonStr -match '(?i)^\s*There are no' -or
            $jsonStr -match '(?i)^\s*You have no' -or
            $jsonStr -match '(?i)^\s*No unread') {
            Write-Host "[Gmail][DEBUG] 0 messages reason: plain-text negative response" -ForegroundColor DarkGray
            Write-Host "[Gmail] No unread messages (plain-text response)." -ForegroundColor DarkGreen
            Log-Action "POLL" "Gmail" "COMPLETE" "detected:0,filtered:0,reason:plain-text"
            return
        }

        # Try multiple patterns to extract JSON
        if ($jsonStr -match '(?s)```(?:json)?\s*(\{.+?\})\s*```') {
            $jsonStr = $Matches[1].Trim()
            $extractPath = "markdown-fence"
        } elseif ($jsonStr -match '(?s)(\{[^{}]*"messages"[^{}]*(?:\{[^{}]*\}[^{}]*)*\})') {
            $jsonStr = $Matches[1].Trim()
            $extractPath = "messages-pattern"
        } elseif ($jsonStr -match '(?s)(\{.*\})') {
            $jsonStr = $Matches[1].Trim()
            $extractPath = "generic-object"
        }
        Write-Host "[Gmail][DEBUG] JSON extraction path: $extractPath" -ForegroundColor DarkGray

        # Guard: if still no JSON shape, log raw and return empty
        if ($jsonStr -notmatch '^\s*\{') {
            Write-Host "[Gmail][DEBUG] 0 messages reason: no JSON shape found in response" -ForegroundColor DarkGray
            Write-Host "[Gmail] No JSON in response, treating as empty. Raw: $($jsonStr.Substring(0,[Math]::Min(120,$jsonStr.Length)))" -ForegroundColor Yellow
            Log-Action "POLL" "Gmail" "NO_JSON" "raw:$($jsonStr.Substring(0,[Math]::Min(80,$jsonStr.Length)))"
            return
        }

        $result = $jsonStr | ConvertFrom-Json

        # Guard: surface MCP-level errors instead of silently returning 0 messages
        if ($result.error) {
            $errMsg = [string]$result.error
            Write-Host "[Gmail] MCP error: $errMsg" -ForegroundColor Red
            Log-Action "POLL" "Gmail" "MCP_ERROR" "err:$($errMsg.Substring(0,[Math]::Min(80,$errMsg.Length)))"
            return
        }

        $msgs   = @($result.messages | Where-Object { $_ -and $_.id })

        # [DEBUG] Message count + first message preview
        Write-Host "[Gmail][DEBUG] Parsed messages array: $($msgs.Count) item(s)" -ForegroundColor DarkGray
        if ($msgs.Count -eq 0) {
            Write-Host "[Gmail][DEBUG] 0 messages reason: JSON parsed OK but messages array is empty" -ForegroundColor DarkGray
            Write-Host "[Gmail] No unread messages found. To confirm: check https://mail.google.com - ensure email is UNREAD (scans all folders: Inbox, Promotions, Social, Updates)." -ForegroundColor DarkGreen
        } else {
            $first = $msgs[0]
            Write-Host "[Gmail][DEBUG] First message: from=$($first.from)  subject=$($first.subject)" -ForegroundColor DarkGray
        }

        Write-Host "[Gmail] $($msgs.Count) message(s) found." -ForegroundColor DarkGreen

        $detectedCount = 0
        $filteredCount = 0
        foreach ($msg in $msgs) {
            if (Test-GmailProcessed $msg.id) { continue }
            if (Test-GmailFilter $msg.from) {
                $filteredCount++
                Add-GmailProcessed $msg.id "filtered" "n/a"
                Log-Action "FILTER" $msg.from "SKIPPED" "msg_id:$($msg.id)"
                continue
            }
            Process-GmailMessage -MsgId $msg.id -From $msg.from -Subject $msg.subject `
                -MsgDate $msg.date -Body $msg.body `
                -HasAttachments ([bool]$msg.hasAttachments) -AttachmentNames $msg.attachmentNames
            $detectedCount++
        }

        $pollMs = [int]((Get-Date) - $pollStart).TotalMilliseconds
        Write-Host "[Gmail] Poll complete: $detectedCount new, $filteredCount filtered  (${pollMs}ms)" -ForegroundColor Green
        Log-Action "POLL" "Gmail" "COMPLETE" "detected:$detectedCount,filtered:$filteredCount,ms:$pollMs,attempt:$($script:GmailPollCount)"

    } catch {
        $errText = $_.Exception.Message -replace "`n",' '
        Write-Host "[Gmail] Poll error: $errText" -ForegroundColor Red
        Log-Action "POLL" "Gmail" "ERROR" "err:$($errText.Substring(0,[Math]::Min(80,$errText.Length)))"
    }
}

# Process a single Gmail message through the full pipeline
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
    # Step 1: Check if already processed
    if (Test-GmailProcessed $MsgId) { return }

    # Step 2: Check filter list
    if (Test-GmailFilter $From) {
        Write-Host "  [Gmail] Filtered: $From - $Subject" -ForegroundColor Yellow
        Log-Action "FILTER" $From "SKIPPED"
        Add-GmailProcessed $MsgId "filtered" "n/a"
        return
    }

    # Step 3: Build attachment notation
    $attachInfo = ""
    if ($HasAttachments -and $AttachmentNames) {
        $attachInfo = ($AttachmentNames -split ",") | ForEach-Object { "- $($_.Trim()) (not downloaded)" }
        $attachInfo = $attachInfo -join "`n"
    }

    # Step 4: Create task file
    $createdFile = New-EmailTaskFile -From $From -Subject $Subject -MsgDate $MsgDate -Body $Body -Attachments $attachInfo

    Write-Host "  [Gmail] New email -> $createdFile" -ForegroundColor Green
    Write-Host "    From: $From" -ForegroundColor Blue
    Write-Host "    Subject: $Subject" -ForegroundColor Blue

    Log-Action "DETECT" $createdFile "Gmail email converted to task" "msg_id:$MsgId"

    # Step 5: Record in state file (before auto-processing so filesystem watcher skips it)
    Add-GmailProcessed $MsgId "processed" $createdFile

    Log-Action "POLL" $createdFile "SUCCESS" "msg_id:$MsgId"

    # Step 6: Auto-process via gmail_email_handler skill
    Invoke-GmailEmailHandler $createdFile
}

# Gmail authentication error handler
function Handle-GmailAuthError {
    param([string]$ErrorType)
    Write-Host "  [Gmail] ERROR: $ErrorType" -ForegroundColor Red
    Write-Host "  [Gmail] Pausing Gmail polling. Check credentials in .env" -ForegroundColor Red
    Log-Action "POLL" "Gmail" "FAIL" "error:$ErrorType"
    Log-Action "ESCALATE" "Gmail" "NEEDS_HUMAN_REVIEW" "error:$ErrorType"
    $script:GmailPaused = $true
}

# Auto-invoke gmail_email_handler skill via Claude CLI with retry
# Returns $true on success, $false after all retries exhausted
function Invoke-GmailEmailHandler {
    param([string]$FileName)
    $maxAttempts = 2
    $retryDelaySec = 10
    $prompt = "Use the gmail_email_handler skill to process Needs_Action/$FileName"
    Write-Host "[Gmail] Auto-processing email via gmail_email_handler: $FileName" -ForegroundColor Cyan
    Log-Action "PROCESS" $FileName "Auto-processing email via gmail_email_handler"
    for ($attempt = 1; $attempt -le $maxAttempts; $attempt++) {
        if ($attempt -gt 1) {
            Write-Host "  [Gmail] Retry attempt $attempt/$maxAttempts in $retryDelaySec seconds..." -ForegroundColor Yellow
            Start-Sleep -Seconds $retryDelaySec
        }
        try {
            $null = & claude -p $prompt 2>&1
            if ($LASTEXITCODE -eq 0) {
                Write-Host "  [Gmail] gmail_email_handler completed successfully" -ForegroundColor Green
                Log-Action "PROCESS" $FileName "SUCCESS" "skill:gmail_email_handler,attempt:$attempt"
                return $true
            }
            Write-Host "  [Gmail] gmail_email_handler failed (exit $LASTEXITCODE)" -ForegroundColor Yellow
            Log-Action "PROCESS" $FileName "FAIL" "attempt:$attempt,exit:$LASTEXITCODE"
        } catch {
            Write-Host "  [Gmail] gmail_email_handler error: $($_.Exception.Message)" -ForegroundColor Red
            Log-Action "PROCESS" $FileName "ERROR" "attempt:$attempt"
        }
    }
    Write-Host "  [Gmail] All retry attempts exhausted for $FileName - manual processing required" -ForegroundColor Red
    Log-Action "ESCALATE" $FileName "AUTO_PROCESS_FAILED" "skill:gmail_email_handler"
    return $false
}

# Check WhatsApp session state file validity
function Get-WhatsAppSessionStatus {
    $sessionFile = Join-Path $ProjectRoot "Secure\whatsapp_session\session_state.json"
    if (-not (Test-Path $sessionFile)) { return @{ Valid=$false; Reason="no session_state.json" } }
    $size = (Get-Item $sessionFile).Length
    if ($size -lt 100) { return @{ Valid=$false; Reason="session file too small ($size bytes)" } }
    try {
        $data = Get-Content $sessionFile -Raw | ConvertFrom-Json
        $waCookies = $data.cookies | Where-Object { $_.domain -match "whatsapp" }
        if ($waCookies.Count -ge 2) {
            $ageH = [math]::Round(((Get-Date) - (Get-Item $sessionFile).LastWriteTime).TotalHours, 1)
            Write-Host "[WhatsApp] Debug: session active with $($waCookies.Count) cookies" -ForegroundColor DarkGray
            return @{ Valid=$true; Cookies=$waCookies.Count; AgeHours=$ageH; Reason="ok" }
        }
        return @{ Valid=$false; Reason="only $($waCookies.Count) WhatsApp cookies (need >= 2)" }
    } catch {
        return @{ Valid=$false; Reason="invalid JSON: $($_.Exception.Message)" }
    }
}

# WhatsApp polling function
function Poll-WhatsApp {
    $pollNow = Get-Date
    $script:LastWhatsAppPollTime = $pollNow
    Log-Action "POLL" "WhatsApp" "Polling for keyword messages" "last_poll:$($pollNow.ToString('yyyy-MM-dd HH:mm:ss'))"
    Write-Host "[WhatsApp] Polling for unread messages... (last_poll: $($pollNow.ToString('HH:mm:ss')))" -ForegroundColor Blue

    # Check session status
    $waStatus = Get-WhatsAppSessionStatus
    if ($waStatus.Valid) {
        Write-Host "[WhatsApp] Session active: $($waStatus.Cookies) cookies, $($waStatus.AgeHours)h old" -ForegroundColor Green
        Write-Host "[WhatsApp] Session loaded from Playwright browser (Secure/whatsapp_session/)" -ForegroundColor Green

        # Detect stuck session: if session file mtime has not changed since last poll AND age > 2h,
        # the periodic save in the MCP server may have stopped -- warn and escalate
        $sessionFilePath = Join-Path $ProjectRoot "Secure\whatsapp_session\session_state.json"
        if (Test-Path $sessionFilePath) {
            $currMtime = (Get-Item $sessionFilePath).LastWriteTime
            if ($script:LastWaSessionMtime -ne $null -and
                $currMtime -eq $script:LastWaSessionMtime -and
                $waStatus.AgeHours -gt 2) {
                Write-Host "[WhatsApp] WARNING: Session file unchanged for >2h ($($waStatus.AgeHours)h) -- possible stuck/stale session" -ForegroundColor Yellow
                Write-Host "[WhatsApp] Consider running: mcp__whatsapp__reset_whatsapp_connection" -ForegroundColor Yellow
                Log-Action "POLL" "WhatsApp" "SESSION_AGE_STUCK" "age_h:$($waStatus.AgeHours),mtime:$($currMtime.ToString('HH:mm:ss'))"
            }
            $script:LastWaSessionMtime = $currMtime
        }
    } else {
        Write-Host "[WhatsApp] No active session: $($waStatus.Reason)" -ForegroundColor Yellow
        Write-Host "[WhatsApp] To set up: powershell -File .claude\setup_whatsapp.ps1" -ForegroundColor Yellow
        Write-Host "[WhatsApp] IMPORTANT: Scan QR in the Playwright window (NOT regular Chrome)" -ForegroundColor Red
        Log-Action "POLL" "WhatsApp" "SKIPPED_NO_SESSION" "reason:$($waStatus.Reason)"
        return
    }

    # Log detection attempt context: check for existing WhatsApp task files in Needs_Action/
    $existingWaFiles = @(Get-ChildItem -Path $WatchDir -Filter "whatsapp_*.md" -ErrorAction SilentlyContinue)
    if ($existingWaFiles.Count -gt 0) {
        Write-Host "[WhatsApp] $($existingWaFiles.Count) existing WhatsApp task file(s) in Needs_Action/ -- no new unread messages expected (MCP server handles detection)" -ForegroundColor DarkGray
        Log-Action "POLL" "WhatsApp" "NO_UNREAD_SKIPPING" "existing_files:$($existingWaFiles.Count)"
    }

    # === MCP AUTO-POLLING (active) ===
    # The whatsapp_fastmcp.py MCP server runs a background keyword polling loop
    # that fires every KEYWORD_POLL_INTERVAL seconds (default: 5 minutes).
    # When a keyword match is found, the MCP server creates whatsapp_*.md files
    # directly in Needs_Action/ -- no external call needed from this watcher.
    #
    # This watcher's role: watch the Needs_Action/ filesystem for those files
    # (handled by Watcher 1 below) and route them through approval_processor.
    #
    # Manual trigger: call force_message_check() MCP tool to poll immediately.
    # Diagnostic:     call diagnose_whatsapp_status() MCP tool for full status.

    Write-Host "[WhatsApp] Session active: $($waStatus.Cookies) cookies, $($waStatus.AgeHours)h old" -ForegroundColor Green
    Write-Host "[WhatsApp] Keyword polling handled by MCP server background task (every 5min)" -ForegroundColor Cyan
    Write-Host "[WhatsApp] Keywords: invoice, payment, urgent, help, pricing" -ForegroundColor DarkCyan
    Write-Host "[WhatsApp] New matches -> Needs_Action/ (auto-created by MCP server)" -ForegroundColor DarkCyan

    # Check for recently created WhatsApp files in Needs_Action/ as confirmation
    $naDir = Join-Path $ProjectRoot "Needs_Action"
    if (Test-Path $naDir) {
        $recentWaFiles = Get-ChildItem -Path $naDir -Filter "whatsapp_*.md" -ErrorAction SilentlyContinue |
            Where-Object { $_.LastWriteTime -gt (Get-Date).AddMinutes(-10) }
        if ($recentWaFiles.Count -gt 0) {
            Write-Host "[WhatsApp] $($recentWaFiles.Count) recent task file(s) found in Needs_Action/" -ForegroundColor Green
            foreach ($f in $recentWaFiles) {
                Write-Host "  -> $($f.Name)" -ForegroundColor Green
            }
        } else {
            Write-Host "[WhatsApp] No new keyword matches in last 10 min (normal if no messages)" -ForegroundColor DarkGray
        }
    }

    Log-Action "POLL" "WhatsApp" "SESSION_ACTIVE" "cookies:$($waStatus.Cookies),polling:mcp_auto,last_poll:$($pollNow.ToString('HH:mm:ss'))"
}

# Process a WhatsApp message with keyword match
function Process-WhatsAppMessage {
    param(
        [string]$Contact,
        [string]$Message,
        [string]$Keyword,
        [string]$MsgTimestamp
    )
    $msgId = "wa_${Contact}_${MsgTimestamp}"

    # Check if already processed
    $stateContent = Get-Content $StateFile -Raw -ErrorAction SilentlyContinue
    if ($stateContent -match [regex]::Escape($msgId)) { return }

    $slug = Get-Slug $Contact
    $filename = "whatsapp_${slug}.md"
    $filepath = Join-Path $WatchDir $filename
    if (Test-Path $filepath) {
        $filename = "whatsapp_${slug}_$(Get-Date -Format 'HHmmss').md"
        $filepath = Join-Path $WatchDir $filename
    }

    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $content = @"
# Incoming WhatsApp Message

## Message Metadata
- **From**: $Contact
- **Keyword Match**: $Keyword
- **Timestamp**: $MsgTimestamp
- **Received by watcher**: $timestamp

## Message
$Message

## Suggested Action
Use whatsapp_message_handler skill to draft a response. Any reply must go through approval_processor before sending.
"@
    $content | Out-File -FilePath $filepath -Encoding UTF8

    Write-Host "  [WhatsApp] Keyword match -> $filename" -ForegroundColor Green
    Write-Host "    From: $Contact" -ForegroundColor Blue
    Write-Host "    Keyword: $Keyword" -ForegroundColor Blue

    Log-Action "DETECT" $filename "WhatsApp keyword match: $Keyword" "contact:$Contact"

    "$msgId|$timestamp|processed|$filename" | Out-File -Append -FilePath $StateFile -Encoding UTF8

    Log-Action "POLL" $filename "SUCCESS" "contact:$Contact,keyword:$Keyword"
}

# WhatsApp error handler
function Handle-WhatsAppError {
    param([string]$ErrorType)
    Write-Host "  [WhatsApp] ERROR: $ErrorType" -ForegroundColor Red
    Write-Host "  [WhatsApp] Pausing WhatsApp polling. Rescan QR code." -ForegroundColor Red
    Log-Action "POLL" "WhatsApp" "FAIL" "error:$ErrorType"
    Log-Action "ESCALATE" "WhatsApp" "NEEDS_HUMAN_REVIEW" "error:$ErrorType"
    $script:WhatsAppPaused = $true
}

# Initialize state file
if (-not (Test-Path $StateFile)) {
    New-Item -ItemType File -Path $StateFile -Force | Out-Null
    Log-Action "INIT" "Watcher" "State file created"
}

$GmailIntervalMin = $GmailPollInterval / 60
$WhatsAppIntervalMin = $WhatsAppPollInterval / 60
Write-Host "+============================================================+" -ForegroundColor Blue
Write-Host "|     Multi-Watcher - Silver Tier                           |" -ForegroundColor Blue
Write-Host "|     Watcher 1: Filesystem (Needs_Action/) - 30s interval  |" -ForegroundColor Blue
Write-Host "|     Watcher 2: Gmail Inbox - ${GmailIntervalMin}min interval               |" -ForegroundColor Blue
Write-Host "|     Watcher 3: WhatsApp - ${WhatsAppIntervalMin}min interval              |" -ForegroundColor Blue
Write-Host "|     Types: email_*, task_*, linkedin_*, whatsapp_*         |" -ForegroundColor Blue
Write-Host "+============================================================+" -ForegroundColor Blue
Write-Host ""
Write-Host ("Multi-watcher started at " + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')) -ForegroundColor Green
Write-Host "Filesystem: $WatchDir" -ForegroundColor Yellow
Write-Host "Gmail: Polling every $GmailIntervalMin minutes" -ForegroundColor Yellow
Write-Host "WhatsApp: Polling every $WhatsAppIntervalMin minutes" -ForegroundColor Yellow
Write-Host "Filters: $FilterFile" -ForegroundColor Yellow
Write-Host "Press Ctrl+C to stop" -ForegroundColor Yellow
Write-Host ""

Log-Action "START" "Watcher" "Multi-watcher started (filesystem + gmail + whatsapp)"

# --- MCP configuration debug at startup ---
$McpJsonPath = Join-Path $ProjectRoot ".mcp.json"
Write-Host "[MCP] Config file: $McpJsonPath" -ForegroundColor DarkCyan
if (Test-Path $McpJsonPath) {
    try {
        $mcpCfg = Get-Content $McpJsonPath -Raw | ConvertFrom-Json
        $mcpServers = @($mcpCfg.mcpServers.PSObject.Properties.Name)
        Write-Host "[MCP] .mcp.json found -- configured servers ($($mcpServers.Count)): $($mcpServers -join ', ')" -ForegroundColor Cyan
        Log-Action "START" "MCP" "CONFIG_FOUND" "servers:$($mcpServers -join ',')"
        foreach ($srvName in $mcpServers) {
            $srvCmd = $mcpCfg.mcpServers.$srvName.command
            Write-Host "[MCP]   $srvName`: command=$srvCmd" -ForegroundColor DarkCyan
        }
    } catch {
        Write-Host "[MCP] ERROR: could not parse .mcp.json -- $($_.Exception.Message)" -ForegroundColor Red
        Log-Action "START" "MCP" "CONFIG_PARSE_ERROR" "error:$($_.Exception.Message)"
    }
} else {
    Write-Host "[MCP] WARNING: .mcp.json not found at $McpJsonPath" -ForegroundColor Red
    Log-Action "START" "MCP" "CONFIG_MISSING" "path:$McpJsonPath"
}
Write-Host ""

# --- Gmail credential status check at startup ---
$gmailStartup = Get-GmailCredentialStatus
Write-Host "[Gmail][ENV] .env path: $EnvFile  exists=$(Test-Path $EnvFile)" -ForegroundColor DarkGray
Write-Host "[Gmail][ENV] CLIENT_ID present=$([bool]$gmailStartup.ClientId -and $gmailStartup.ClientId -ne '(not set)')  SECRET present=$($gmailStartup.HasSecret)  TOKEN present=$($gmailStartup.HasToken)" -ForegroundColor DarkGray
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

# --- WhatsApp session status check at startup ---
$waStartupStatus = Get-WhatsAppSessionStatus
if ($waStartupStatus.Valid) {
    Write-Host "[WhatsApp] Session active -- using Playwright browser ($($waStartupStatus.Cookies) cookies, $($waStartupStatus.AgeHours)h old)" -ForegroundColor Green
    Log-Action "START" "WhatsApp" "SESSION_RESTORED" "cookies:$($waStartupStatus.Cookies),age_h:$($waStartupStatus.AgeHours)"
} else {
    Write-Host "[WhatsApp] No session -- launching Playwright browser for QR scan" -ForegroundColor Yellow
    Write-Host "[WhatsApp] Run: powershell -File .claude\setup_whatsapp.ps1" -ForegroundColor Yellow
    Write-Host "[WhatsApp] IMPORTANT: Scan QR in the Playwright window, NOT in regular Chrome" -ForegroundColor Red
    Log-Action "START" "WhatsApp" "NO_SESSION" "reason:$($waStartupStatus.Reason)"
}
Write-Host ""

# Track poll timing
$LoopCount = 0
$GmailLoops = [math]::Max(1, [math]::Floor($GmailPollInterval / 30))
$WhatsAppLoops = [math]::Max(1, [math]::Floor($WhatsAppPollInterval / 30))
$WhatsAppLoopCount = 0

# Main watch loop (dual-watcher: filesystem every 30s, Gmail every GmailPollInterval)
try {
    while ($true) {

        # --- WATCHER 1: Filesystem (every 30 seconds) ---
        try {
            $newFiles = Get-ChildItem -Path $WatchDir -Filter "*.md" -File -ErrorAction SilentlyContinue
            $stateContent = Get-Content $StateFile -Raw -ErrorAction SilentlyContinue
            $unprocessedCount = ($newFiles | Where-Object { $stateContent -notmatch [regex]::Escape($_.Name) }).Count
            $totalFiles = ($newFiles | Measure-Object).Count

            # Log each scan attempt with reason (unprocessed count, total)
            if ($totalFiles -gt 0) {
                Write-Host "[Filesystem] Scan: $totalFiles file(s) in Needs_Action/, $unprocessedCount unprocessed" -ForegroundColor DarkGray
                Log-Action "DETECT_ATTEMPT" "Filesystem" "Scan complete" "total:$totalFiles,unprocessed:$unprocessedCount"
            } elseif ($LoopCount -eq 0) {
                # Log "nothing to process" only occasionally (on Gmail-poll ticks) to avoid log spam
                Write-Host "[Filesystem] Scan: Needs_Action/ is empty" -ForegroundColor DarkGray
                Log-Action "DETECT_ATTEMPT" "Filesystem" "No files in Needs_Action/" "unread_count:0"
            }

            foreach ($file in $newFiles) {
                $filename = $file.Name

                # Check if this file has been processed (using $stateContent read above)
                if ($stateContent -notmatch [regex]::Escape($filename)) {
                    Write-Host ">> New task detected: $filename" -ForegroundColor Green
                    $detectedAt = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
                    Log-Action "DETECT" $filename "New file in Needs_Action/" "detected_at:$detectedAt"

                    # Determine file type and action
                    $skillType = "task"
                    if ($filename -match "^email_") {
                        Write-Host "  Type: Email draft request" -ForegroundColor Blue
                        $skillType = "email"
                    }
                    elseif ($filename -match "^linkedin_") {
                        Write-Host "  Type: LinkedIn content request" -ForegroundColor Blue
                        Write-Host "  Action: Use linkedin_poster skill (draft mode)" -ForegroundColor Yellow
                        $skillType = "linkedin"
                    }
                    elseif ($filename -match "^whatsapp_") {
                        Write-Host "  Type: WhatsApp message" -ForegroundColor Blue
                        Write-Host "  Action: Use whatsapp_message_handler skill" -ForegroundColor Yellow
                        $skillType = "whatsapp"
                    }
                    elseif ($filename -match "^task_") {
                        Write-Host "  Type: Task planning request" -ForegroundColor Blue
                        Write-Host "  Action: Use plan_generator skill" -ForegroundColor Yellow
                    }
                    else {
                        Write-Host "  Type: General task" -ForegroundColor Blue
                        Write-Host "  Action: Use plan_generator skill" -ForegroundColor Yellow
                    }

                    # Mark as detected in state file before processing (prevents re-detection on restart)
                    try {
                        $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
                        $stateLine = $filename + [char]124 + $ts + [char]124 + "detected"
                        Add-Content -Path $StateFile -Value $stateLine -Encoding UTF8
                    }
                    catch {
                        Write-Host "STATE WRITE FAILED - Could not record: $filename" -ForegroundColor Red
                    }

                    # Auto-process email files; notify user for other types
                    if ($skillType -eq "email") {
                        # Auto-process via gmail_email_handler (creates draft + submits to approval queue)
                        Invoke-GmailEmailHandler $filename
                    }
                    else {
                        Write-Host ""
                        Write-Host "-----------------------------------------------------------" -ForegroundColor Green
                        Write-Host "Claude Code Processing Required:" -ForegroundColor Green
                        Write-Host "File: $filename" -ForegroundColor Green
                        Write-Host ""
                        if ($skillType -eq "linkedin") {
                            Write-Host "Suggested prompt for Claude Code:" -ForegroundColor Yellow
                            Write-Host "  Use the linkedin_poster skill to draft a post from $filename" -ForegroundColor Blue
                        }
                        elseif ($skillType -eq "whatsapp") {
                            Write-Host "Suggested prompt for Claude Code:" -ForegroundColor Yellow
                            Write-Host "  Use the whatsapp_message_handler skill to process $filename" -ForegroundColor Blue
                        }
                        else {
                            Write-Host "Suggested prompt for Claude Code:" -ForegroundColor Yellow
                            Write-Host "  Use the plan_generator skill to process $filename" -ForegroundColor Blue
                        }
                        Write-Host "-----------------------------------------------------------" -ForegroundColor Green
                        Write-Host ""
                        Log-Action "NOTIFY" $filename "User notified for processing"
                    }
                }
            }
        }
        catch {
            Write-Host "Filesystem error during scan: $($_.Exception.Message)" -ForegroundColor Red
        }

        # --- WATCHER 2: Gmail Inbox (every GmailPollInterval) ---
        $LoopCount++
        if ($LoopCount -ge $GmailLoops -and -not $GmailPaused) {
            $LoopCount = 0
            try {
                Poll-Gmail
            }
            catch {
                Write-Host "Gmail error during poll: $($_.Exception.Message)" -ForegroundColor Red
            }
        }

        # --- WATCHER 3: WhatsApp (every WhatsAppPollInterval) ---
        $WhatsAppLoopCount++
        if ($WhatsAppLoopCount -ge $WhatsAppLoops -and -not $WhatsAppPaused) {
            $WhatsAppLoopCount = 0
            try {
                Poll-WhatsApp
            }
            catch {
                Write-Host "WhatsApp error during poll: $($_.Exception.Message)" -ForegroundColor Red
            }
        }

        # Sleep interval (filesystem tick: 30 seconds)
        Start-Sleep -Seconds 30
    }
}
catch {
    Write-Host "Multi-watcher stopped" -ForegroundColor Yellow
    Log-Action "STOP" "Watcher" "User interrupted"
}
