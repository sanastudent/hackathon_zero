#!/bin/bash
# Filesystem Watcher for Silver Tier
# Monitors Needs_Action/ folder for new tasks
# Supports: email_*.md, task_*.md, linkedin_*.md file types

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WATCH_DIR="$PROJECT_ROOT/Needs_Action"
PLANS_DIR="$PROJECT_ROOT/Plans"
LOGS_DIR="$PROJECT_ROOT/Logs"
LOG_FILE="$LOGS_DIR/actions.log"
STATE_FILE="$PROJECT_ROOT/.claude/watcher_state.txt"
FILTER_FILE="$PROJECT_ROOT/.claude/gmail_filters.txt"
SCHEDULE_FILE="$PROJECT_ROOT/.claude/schedule_config.txt"
WHATSAPP_KEYWORDS_FILE="$PROJECT_ROOT/.claude/schedule_config.txt"

# Read Gmail poll interval from schedule config (default: 5 minutes = 300 seconds)
GMAIL_POLL_INTERVAL=300
WHATSAPP_POLL_INTERVAL=300  # Default: 5 minutes (same as Gmail)
if [ -f "$SCHEDULE_FILE" ]; then
    interval_min=$(grep "^gmail_poll_interval_minutes=" "$SCHEDULE_FILE" 2>/dev/null | cut -d= -f2)
    if [ -n "$interval_min" ]; then
        GMAIL_POLL_INTERVAL=$((interval_min * 60))
    fi
fi

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging function (supports optional 4th field for external IDs)
log_action() {
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    if [ -n "$4" ]; then
        echo "$timestamp | $1 | $2 | $3 | $4" >> "$LOG_FILE"
    else
        echo "$timestamp | $1 | $2 | $3" >> "$LOG_FILE"
    fi
}

# Generate URL-safe slug from subject line
slugify() {
    echo "$1" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9]/_/g' | sed 's/__*/_/g' | sed 's/^_//' | sed 's/_$//' | cut -c1-60
}

# Check if an email address matches the filter list
# Returns 0 (true) if filtered, 1 (false) if not filtered
check_gmail_filter() {
    local sender="$1"
    if [ ! -f "$FILTER_FILE" ]; then
        return 1
    fi
    while IFS= read -r line; do
        # Skip comments and empty lines
        [[ "$line" =~ ^#.*$ ]] && continue
        [[ -z "$line" ]] && continue
        line=$(echo "$line" | tr -d '[:space:]')
        # Domain wildcard match: *@domain.com
        if [[ "$line" == \*@* ]]; then
            local domain="${line#\*@}"
            if [[ "$sender" == *@"$domain" ]]; then
                return 0
            fi
        # Exact match
        elif [[ "$sender" == "$line" ]]; then
            return 0
        fi
    done < "$FILTER_FILE"
    return 1
}

# Check if a Gmail message ID has been processed
is_gmail_processed() {
    local msg_id="$1"
    if grep -q "^$msg_id|" "$STATE_FILE" 2>/dev/null; then
        return 0
    fi
    return 1
}

# Record a processed Gmail message in the [GMAIL] section of state file
record_gmail_processed() {
    local msg_id="$1"
    local status="$2"
    local target_file="$3"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo "$msg_id|$timestamp|$status|$target_file" >> "$STATE_FILE"
}

# Create an email task file in Needs_Action/ from Gmail message data
# Arguments: from, subject, date, body, attachment_info
create_email_task_file() {
    local from="$1"
    local subject="$2"
    local msg_date="$3"
    local body="$4"
    local attachments="$5"
    local slug=$(slugify "$subject")
    local filename="email_${slug}.md"
    local filepath="$WATCH_DIR/$filename"

    # Avoid filename collisions
    if [ -f "$filepath" ]; then
        filename="email_${slug}_$(date '+%H%M%S').md"
        filepath="$WATCH_DIR/$filename"
    fi

    cat > "$filepath" << EMAILEOF
# Incoming Email

## Email Metadata
- **From**: $from
- **Subject**: $subject
- **Date**: $msg_date
- **Received by watcher**: $(date '+%Y-%m-%d %H:%M:%S')

## Body
$body
EMAILEOF

    # Append attachment section if present
    if [ -n "$attachments" ]; then
        cat >> "$filepath" << ATTACHEOF

## Attachments (not downloaded)
$attachments
ATTACHEOF
    fi

    echo "$filename"
}

# Gmail polling function
# Polls Gmail inbox using gmail_list_unread MCP tool
# Creates email_*.md task files in Needs_Action/ for new unread messages
poll_gmail() {
    LAST_GMAIL_POLL_TIME=$(date '+%Y-%m-%d %H:%M:%S')
    log_action "POLL" "Gmail" "Polling inbox" "last_poll:$LAST_GMAIL_POLL_TIME"

    echo -e "${BLUE}[Gmail] last_poll: $(date '+%H:%M:%S')${NC}"

    # Call gmail_list_unread MCP tool via Claude Code
    # NOTE: In production, this invokes the MCP server. The watcher script
    # outputs instructions for Claude Code to execute the MCP call.
    # The actual MCP invocation happens when Claude Code processes the watcher output.

    echo -e "${BLUE}[Gmail] Polling inbox for unread messages...${NC}"

    # === MCP INTEGRATION POINT ===
    # When Gmail MCP server is connected, replace this block with actual MCP call:
    #   result=$(claude --tool gmail_list_unread '{"max_results": 10}')
    #
    # For each message in result.messages:
    #   1. Check if msg.id is already in [GMAIL] state section
    #   2. Check if msg.from matches gmail_filters.txt
    #   3. If new and not filtered: get full message, create task file, mark read
    #   4. If filtered: log as FILTER and record in state
    #
    # The implementation below defines the processing pipeline that will be
    # activated when MCP credentials are configured.

    echo -e "${YELLOW}[Gmail] MCP server status: Awaiting credential setup${NC}"
    echo -e "${YELLOW}[Gmail] Configure .env with Gmail OAuth credentials to activate${NC}"

    log_action "POLL" "Gmail" "SKIPPED_NO_CREDENTIALS"

    # === POST-MCP INTEGRATION: Add summary log after processing ===
    # When MCP is active and messages are processed, log completion:
    #   local detected_count=<number of new messages processed>
    #   local filtered_count=<number of filtered messages>
    #   log_action "POLL" "Gmail" "COMPLETE" "detected:$detected_count,filtered:$filtered_count"
}

# Gmail message processing pipeline (called per message when MCP is active)
# This function processes a single Gmail message through the full pipeline:
#   filter check → duplicate check → fetch full message → create task → mark read
process_gmail_message() {
    local msg_id="$1"
    local from="$2"
    local subject="$3"
    local msg_date="$4"
    local snippet="$5"
    local has_attachments="$6"
    local attachment_names="$7"

    # Step 1: Check if already processed
    if is_gmail_processed "$msg_id"; then
        return 0
    fi

    # Step 2: Check filter list
    if check_gmail_filter "$from"; then
        echo -e "${YELLOW}  [Gmail] Filtered: $from - $subject${NC}"
        log_action "FILTER" "$from" "SKIPPED"
        record_gmail_processed "$msg_id" "filtered" "n/a"
        return 0
    fi

    # Step 3: Fetch full message body via gmail_get_message MCP tool
    # In production: body=$(claude --tool gmail_get_message "{\"message_id\": \"$msg_id\"}" | jq -r '.body_text')
    local body="$snippet"  # Fallback to snippet if full body unavailable

    # Step 4: Build attachment notation
    local attach_info=""
    if [ "$has_attachments" = "true" ] && [ -n "$attachment_names" ]; then
        attach_info=$(echo "$attachment_names" | tr ',' '\n' | while read -r att; do
            echo "- $att (not downloaded)"
        done)
    fi

    # Step 5: Create task file in Needs_Action/
    local created_file=$(create_email_task_file "$from" "$subject" "$msg_date" "$body" "$attach_info")

    echo -e "${GREEN}  [Gmail] New email → $created_file${NC}"
    echo -e "${BLUE}    From: $from${NC}"
    echo -e "${BLUE}    Subject: $subject${NC}"

    log_action "DETECT" "$created_file" "Gmail email converted to task" "msg_id:$msg_id"

    # Step 6: Mark as read via gmail_mark_read MCP tool
    # In production: claude --tool gmail_mark_read "{\"message_id\": \"$msg_id\"}"

    # Step 7: Record in state file (before auto-processing so filesystem watcher skips it)
    record_gmail_processed "$msg_id" "processed" "$created_file"

    log_action "POLL" "$created_file" "SUCCESS" "msg_id:$msg_id"

    # Step 8: Auto-process via gmail_email_handler skill
    invoke_gmail_email_handler "$created_file"
}

# Gmail authentication error handler
handle_gmail_auth_error() {
    local error_type="$1"
    echo -e "\033[0;31m  [Gmail] ERROR: $error_type${NC}"
    echo -e "\033[0;31m  [Gmail] Pausing Gmail polling. Check credentials in .env${NC}"
    log_action "POLL" "Gmail" "FAIL" "error:$error_type"
    log_action "ESCALATE" "Gmail" "NEEDS_HUMAN_REVIEW" "error:$error_type"
    GMAIL_PAUSED=true
}

# Auto-invoke gmail_email_handler skill via Claude CLI with retry
# Returns 0 on success, 1 after all retries exhausted
invoke_gmail_email_handler() {
    local filename="$1"
    local max_attempts=2
    local retry_delay=10
    local prompt="Use the gmail_email_handler skill to process Needs_Action/$filename"
    echo -e "${BLUE}[Gmail] Auto-processing email via gmail_email_handler: $filename${NC}"
    log_action "PROCESS" "$filename" "Auto-processing email via gmail_email_handler"
    for attempt in $(seq 1 $max_attempts); do
        if [ "$attempt" -gt 1 ]; then
            echo -e "${YELLOW}  [Gmail] Retry attempt $attempt/$max_attempts in ${retry_delay}s...${NC}"
            sleep "$retry_delay"
        fi
        claude -p "$prompt" > /dev/null 2>&1
        local exit_code=$?
        if [ "$exit_code" -eq 0 ]; then
            echo -e "${GREEN}  [Gmail] gmail_email_handler completed successfully${NC}"
            log_action "PROCESS" "$filename" "SUCCESS" "skill:gmail_email_handler,attempt:$attempt"
            return 0
        fi
        echo -e "${YELLOW}  [Gmail] gmail_email_handler failed (exit $exit_code)${NC}"
        log_action "PROCESS" "$filename" "FAIL" "attempt:$attempt,exit:$exit_code"
    done
    echo -e "\033[0;31m  [Gmail] All retry attempts exhausted for $filename - manual processing required${NC}"
    log_action "ESCALATE" "$filename" "AUTO_PROCESS_FAILED" "skill:gmail_email_handler"
    return 1
}

# Flag for Gmail auth pause
GMAIL_PAUSED=false

# Last-poll timestamps (ISO format, updated each time a watcher runs)
LAST_WHATSAPP_POLL_TIME=""
LAST_GMAIL_POLL_TIME=""
LAST_WA_SESSION_MTIME=""  # mtime of session_state.json at last poll (for stuck-session detection)

# WhatsApp polling function
# Polls WhatsApp via FastMCP server for unread messages matching keywords
poll_whatsapp() {
    LAST_WHATSAPP_POLL_TIME=$(date '+%Y-%m-%d %H:%M:%S')
    log_action "POLL" "WhatsApp" "Polling for keyword messages" "last_poll:$LAST_WHATSAPP_POLL_TIME"

    echo -e "${BLUE}[WhatsApp] Polling for unread messages... (last_poll: $(date '+%H:%M:%S'))${NC}"

    # Detect stuck session: if session_state.json mtime hasn't changed since last poll AND is >2h old
    local session_file="$PROJECT_ROOT/Secure/whatsapp_session/session_state.json"
    if [ -f "$session_file" ]; then
        local curr_mtime
        curr_mtime=$(stat -c "%Y" "$session_file" 2>/dev/null || stat -f "%m" "$session_file" 2>/dev/null)
        local now_ts
        now_ts=$(date +%s)
        local age_sec=$(( now_ts - curr_mtime ))
        if [ -n "$LAST_WA_SESSION_MTIME" ] && [ "$curr_mtime" = "$LAST_WA_SESSION_MTIME" ] && [ "$age_sec" -gt 7200 ]; then
            echo -e "${YELLOW}[WhatsApp] WARNING: Session file unchanged for >2h (age=${age_sec}s) -- possible stuck session${NC}"
            log_action "POLL" "WhatsApp" "SESSION_AGE_STUCK" "age_sec:$age_sec"
        fi
        LAST_WA_SESSION_MTIME="$curr_mtime"
    fi

    # Check for existing WhatsApp task files in Needs_Action/ (MCP server handles detection)
    local existing_wa_files
    existing_wa_files=$(find "$WATCH_DIR" -maxdepth 1 -name "whatsapp_*.md" -type f 2>/dev/null | wc -l | tr -d ' ')
    if [ "$existing_wa_files" -gt 0 ]; then
        echo -e "\033[0;37m[WhatsApp] $existing_wa_files existing WhatsApp task file(s) in Needs_Action/ -- no new unread messages expected (MCP server handles detection)\033[0m"
        log_action "POLL" "WhatsApp" "NO_UNREAD_SKIPPING" "existing_files:$existing_wa_files"
    fi

    # === MCP INTEGRATION POINT ===
    # When WhatsApp MCP server is connected, replace this block with actual MCP call:
    #   result=$(claude --tool monitor_keywords '{"keywords": ["invoice","payment","urgent","help","pricing"]}')
    #
    # For each match in result.matches:
    #   1. Check if message ID already in [WHATSAPP] state section
    #   2. Create whatsapp_[contact-slug].md task file in Needs_Action/
    #   3. Record in state file under [WHATSAPP] section
    #   4. Log detection to actions.log
    #
    # Activated when WhatsApp session is established via QR code scan.

    echo -e "${YELLOW}[WhatsApp] MCP server status: Awaiting session setup${NC}"
    echo -e "${YELLOW}[WhatsApp] Run whatsapp_fastmcp.py and scan QR code to activate${NC}"

    log_action "POLL" "WhatsApp" "SKIPPED_NO_SESSION"
}

# WhatsApp message processing pipeline (called per keyword match)
process_whatsapp_message() {
    local contact="$1"
    local message="$2"
    local keyword="$3"
    local msg_timestamp="$4"
    local msg_id="wa_${contact}_${msg_timestamp}"

    # Check if already processed
    if grep -q "$msg_id" "$STATE_FILE" 2>/dev/null; then
        return 0
    fi

    local slug=$(slugify "$contact")
    local filename="whatsapp_${slug}.md"
    local filepath="$WATCH_DIR/$filename"

    # Avoid filename collisions
    if [ -f "$filepath" ]; then
        filename="whatsapp_${slug}_$(date '+%H%M%S').md"
        filepath="$WATCH_DIR/$filename"
    fi

    cat > "$filepath" << WAEOF
# Incoming WhatsApp Message

## Message Metadata
- **From**: $contact
- **Keyword Match**: $keyword
- **Timestamp**: $msg_timestamp
- **Received by watcher**: $(date '+%Y-%m-%d %H:%M:%S')

## Message
$message

## Suggested Action
Use whatsapp_message_handler skill to draft a response. Any reply must go through approval_processor before sending.
WAEOF

    echo -e "${GREEN}  [WhatsApp] Keyword match → $filename${NC}"
    echo -e "${BLUE}    From: $contact${NC}"
    echo -e "${BLUE}    Keyword: $keyword${NC}"

    log_action "DETECT" "$filename" "WhatsApp keyword match: $keyword" "contact:$contact"

    # Record in state file under [WHATSAPP] section
    echo "$msg_id|$(date '+%Y-%m-%d %H:%M:%S')|processed|$filename" >> "$STATE_FILE"

    log_action "POLL" "$filename" "SUCCESS" "contact:$contact,keyword:$keyword"
}

# Flag for WhatsApp session pause
WHATSAPP_PAUSED=false

# WhatsApp authentication error handler
handle_whatsapp_error() {
    local error_type="$1"
    echo -e "\033[0;31m  [WhatsApp] ERROR: $error_type${NC}"
    echo -e "\033[0;31m  [WhatsApp] Pausing WhatsApp polling. Rescan QR code.${NC}"
    log_action "POLL" "WhatsApp" "FAIL" "error:$error_type"
    log_action "ESCALATE" "WhatsApp" "NEEDS_HUMAN_REVIEW" "error:$error_type"
    WHATSAPP_PAUSED=true
}

# Initialize state file if it doesn't exist
if [ ! -f "$STATE_FILE" ]; then
    touch "$STATE_FILE"
    log_action "INIT" "Watcher" "State file created"
fi

echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║     Multi-Watcher - Silver Tier                           ║${NC}"
echo -e "${BLUE}║     Watcher 1: Filesystem (Needs_Action/) — 30s interval  ║${NC}"
echo -e "${BLUE}║     Watcher 2: Gmail Inbox — ${GMAIL_POLL_INTERVAL}s interval               ║${NC}"
echo -e "${BLUE}║     Watcher 3: WhatsApp — ${WHATSAPP_POLL_INTERVAL}s interval              ║${NC}"
echo -e "${BLUE}║     Types: email_*, task_*, linkedin_*, whatsapp_*         ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${GREEN}✓ Multi-watcher started at $(date '+%Y-%m-%d %H:%M:%S')${NC}"
echo -e "${YELLOW}Filesystem: $WATCH_DIR${NC}"
echo -e "${YELLOW}Gmail: Polling every $((GMAIL_POLL_INTERVAL / 60)) minutes${NC}"
echo -e "${YELLOW}WhatsApp: Polling every $((WHATSAPP_POLL_INTERVAL / 60)) minutes${NC}"
echo -e "${YELLOW}Filters: $FILTER_FILE${NC}"
echo -e "${YELLOW}Press Ctrl+C to stop${NC}"
echo ""

log_action "START" "Watcher" "Multi-watcher started (filesystem + gmail + whatsapp)"

# Track poll timing (poll every N seconds based on 30s loop tick)
LOOP_COUNT=0
GMAIL_LOOPS=$((GMAIL_POLL_INTERVAL / 30))
if [ "$GMAIL_LOOPS" -lt 1 ]; then GMAIL_LOOPS=1; fi
WHATSAPP_LOOPS=$((WHATSAPP_POLL_INTERVAL / 30))
if [ "$WHATSAPP_LOOPS" -lt 1 ]; then WHATSAPP_LOOPS=1; fi
WHATSAPP_LOOP_COUNT=0

# Main watch loop (dual-watcher: filesystem every 30s, Gmail every GMAIL_POLL_INTERVAL)
while true; do

    # ═══════════════════════════════════════════════
    # WATCHER 1: Filesystem (every 30 seconds)
    # ═══════════════════════════════════════════════
    new_files=$(find "$WATCH_DIR" -maxdepth 1 -name "*.md" -type f 2>/dev/null)

    # Log each scan attempt with reason (total files, unprocessed count)
    total_files=$(echo "$new_files" | grep -c . 2>/dev/null || echo 0)
    if [ -n "$new_files" ] && [ "$total_files" -gt 0 ]; then
        unprocessed=0
        while IFS= read -r _f; do
            _fn=$(basename "$_f")
            grep -q "$_fn" "$STATE_FILE" 2>/dev/null || unprocessed=$((unprocessed + 1))
        done <<< "$new_files"
        log_action "DETECT_ATTEMPT" "Filesystem" "Scan complete" "total:$total_files,unprocessed:$unprocessed"
    else
        # Log "empty" only once per Gmail-poll cycle (LOOP_COUNT=0) to avoid log spam
        if [ "$LOOP_COUNT" -eq 0 ]; then
            log_action "DETECT_ATTEMPT" "Filesystem" "No files in Needs_Action/" "unread_count:0"
        fi
    fi

    if [ -n "$new_files" ]; then
        while IFS= read -r file; do
            filename=$(basename "$file")

            # Check if this file has been processed (search FILESYSTEM section)
            if ! grep -q "$filename" "$STATE_FILE" 2>/dev/null; then
                detected_at=$(date '+%Y-%m-%d %H:%M:%S')
                echo -e "${GREEN}▶ [Filesystem] New task detected: $filename${NC}"
                log_action "DETECT" "$filename" "New file in Needs_Action/" "detected_at:$detected_at"

                # Determine file type and action
                if [[ "$filename" == email_* ]]; then
                    echo -e "${BLUE}  -> Type: Email draft request${NC}"
                    skill_type="email"
                elif [[ "$filename" == linkedin_* ]]; then
                    echo -e "${BLUE}  -> Type: LinkedIn content request${NC}"
                    echo -e "${YELLOW}  -> Action: Use linkedin_poster skill (draft mode)${NC}"
                    skill_type="linkedin"
                elif [[ "$filename" == whatsapp_* ]]; then
                    echo -e "${BLUE}  -> Type: WhatsApp message${NC}"
                    echo -e "${YELLOW}  -> Action: Use whatsapp_message_handler skill${NC}"
                    skill_type="whatsapp"
                elif [[ "$filename" == task_* ]]; then
                    echo -e "${BLUE}  -> Type: Task planning request${NC}"
                    echo -e "${YELLOW}  -> Action: Use plan_generator skill${NC}"
                    skill_type="task"
                else
                    echo -e "${BLUE}  -> Type: General task${NC}"
                    echo -e "${YELLOW}  -> Action: Use plan_generator skill${NC}"
                    skill_type="task"
                fi

                # Mark as detected in state file before processing (prevents re-detection on restart)
                echo "$filename|$(date '+%Y-%m-%d %H:%M:%S')|detected" >> "$STATE_FILE"

                # Auto-process email files; notify user for other types
                if [ "$skill_type" == "email" ]; then
                    # Auto-process via gmail_email_handler (creates draft + submits to approval queue)
                    invoke_gmail_email_handler "$filename"
                else
                    echo ""
                    echo -e "${GREEN}===========================================================>${NC}"
                    echo -e "${GREEN}Claude Code Processing Required:${NC}"
                    echo -e "${GREEN}File: $filename${NC}"
                    echo ""
                    if [ "$skill_type" == "linkedin" ]; then
                        echo -e "${YELLOW}Suggested prompt for Claude Code:${NC}"
                        echo -e "${BLUE}\"Use the linkedin_poster skill to draft a post from $filename\"${NC}"
                    elif [ "$skill_type" == "whatsapp" ]; then
                        echo -e "${YELLOW}Suggested prompt for Claude Code:${NC}"
                        echo -e "${BLUE}\"Use the whatsapp_message_handler skill to process $filename\"${NC}"
                    else
                        echo -e "${YELLOW}Suggested prompt for Claude Code:${NC}"
                        echo -e "${BLUE}\"Use the plan_generator skill to process $filename\"${NC}"
                    fi
                    echo -e "${GREEN}===========================================================>${NC}"
                    echo ""
                    log_action "NOTIFY" "$filename" "User notified for processing"
                fi
            fi
        done <<< "$new_files"
    fi

    # ═══════════════════════════════════════════════
    # WATCHER 2: Gmail Inbox (every GMAIL_POLL_INTERVAL seconds)
    # ═══════════════════════════════════════════════
    LOOP_COUNT=$((LOOP_COUNT + 1))
    if [ "$LOOP_COUNT" -ge "$GMAIL_LOOPS" ] && [ "$GMAIL_PAUSED" = false ]; then
        LOOP_COUNT=0
        poll_gmail
    fi

    # ═══════════════════════════════════════════════
    # WATCHER 3: WhatsApp (every WHATSAPP_POLL_INTERVAL seconds)
    # ═══════════════════════════════════════════════
    WHATSAPP_LOOP_COUNT=$((WHATSAPP_LOOP_COUNT + 1))
    if [ "$WHATSAPP_LOOP_COUNT" -ge "$WHATSAPP_LOOPS" ] && [ "$WHATSAPP_PAUSED" = false ]; then
        WHATSAPP_LOOP_COUNT=0
        poll_whatsapp
    fi

    # Sleep interval (filesystem tick: 30 seconds)
    sleep 30
done
