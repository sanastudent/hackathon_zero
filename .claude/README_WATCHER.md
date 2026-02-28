# Filesystem Watcher - Bronze Tier

## Overview
The Filesystem Watcher monitors the `Needs_Action/` folder for new task files and alerts you to process them with Claude Code.

## How It Works
1. Watches `Needs_Action/` folder every 30 seconds
2. Detects new `.md` files (emails, tasks, requests)
3. Identifies file type (email vs. task)
4. Notifies you with suggested Claude Code prompt
5. Logs all activity to `Logs/actions.log`
6. Maintains state in `.claude/watcher_state.txt`

## Bronze Tier Behavior
- **Human-in-the-loop**: Notifies you but doesn't auto-process
- **No automation**: You manually run Claude Code prompts
- **Safe and simple**: Just monitoring, no file modifications
- **Local only**: No external connections

## Usage

### Option 1: Bash (Git Bash on Windows)
```bash
# Start the watcher
cd C:\Users\User\Desktop\hackathon_zero
bash .claude/watcher.sh
```

### Option 2: PowerShell (Native Windows)
```powershell
# Start the watcher
cd C:\Users\User\Desktop\hackathon_zero
.\\.claude\watcher.ps1
```

## Testing the Watcher

### Test 1: Email Draft Request
1. Start the watcher
2. Create a test email file:
   ```bash
   # In another terminal/Claude Code session
   echo "FROM: test@example.com
   SUBJECT: Test email
   DATE: 2026-02-14

   This is a test email. Please draft a response." > Needs_Action/email_test_inquiry.md
   ```
3. Watch for notification in watcher terminal
4. Process with Claude Code using suggested prompt

### Test 2: Task Planning Request
1. Watcher should be running
2. Create a test task file:
   ```bash
   echo "# Research Cloud Providers

   Need to research AWS vs Azure vs GCP for our new project.
   Focus on cost, scalability, and ease of use.

   Deadline: End of week" > Needs_Action/task_research_cloud.md
   ```
3. Watch for notification
4. Process with Claude Code

## File Naming Conventions

The watcher recognizes these patterns:
- `email_*.md` → Triggers email_draft_responder skill suggestion
- `task_*.md` → Triggers plan_generator skill suggestion
- `*.md` (other) → Defaults to plan_generator skill

## What Gets Logged

All activity is logged to `Logs/actions.log`:
```
2026-02-14 10:30:00 | START | Watcher | Filesystem watcher started
2026-02-14 10:35:00 | DETECT | email_test_inquiry.md | New file in Needs_Action/
2026-02-14 10:35:00 | NOTIFY | email_test_inquiry.md | User notified for processing
```

## State Tracking

Processed files are tracked in `.claude/watcher_state.txt`:
```
email_test_inquiry.md|2026-02-14 10:35:00|detected
task_research_cloud.md|2026-02-14 11:00:00|detected
```

This prevents duplicate notifications for the same file.

## Stopping the Watcher

Press `Ctrl+C` in the watcher terminal to stop.

## Troubleshooting

### Watcher not detecting files
- Ensure files are `.md` format
- Check file is in `Needs_Action/` (not subdirectory)
- Verify file isn't in `.claude/watcher_state.txt` already

### Watcher script won't run (Bash)
```bash
# Make executable
chmod +x .claude/watcher.sh
```

### Watcher script won't run (PowerShell)
```powershell
# Allow script execution (run as Administrator)
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### Date formatting errors in PowerShell
PowerShell string interpolation with `Get-Date -Format` inside `"$(...)"` can cause Unicode encoding issues. The watcher uses string concatenation instead:
```powershell
# Bad (may fail with Unicode errors):
Write-Host "Started at $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"

# Good (used in watcher.ps1):
Write-Host ("Started at " + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
```

### Log file locked / write failures
The watcher retries log writes up to 3 times with 1-second delays. If all retries fail, it writes to console and continues monitoring without crashing. Common causes:
- Another process has `Logs/actions.log` open exclusively
- Disk is full or path is read-only
- Antivirus scanning the file during write

To diagnose: check if another process locks the log file:
```powershell
# Check for file locks (requires Handle from Sysinternals)
handle.exe actions.log
```

### WhatsApp MCP server shows traceback on Ctrl+C
This was fixed — the server now handles `KeyboardInterrupt` and `CancelledError` gracefully. If you still see tracebacks, ensure you're running the latest `whatsapp_fastmcp.py`. The server also registers `SIGINT`/`SIGTERM` handlers for clean shutdown.

### WhatsApp MCP server won't start
1. Check Python dependencies: `pip install "mcp[cli]" playwright`
2. Install Chromium: `playwright install chromium`
3. Verify session directory exists: `Secure/whatsapp_session/`
4. Check logs in `Logs/actions.log` for `WHATSAPP | Server | *` entries

### Running the verification test suite
```powershell
powershell -ExecutionPolicy Bypass -File .claude/test_whatsapp_final.ps1
```
This tests all fixes: date formatting, log retries, error recovery, and MCP server signal handling.

## Silver Tier Upgrade Path

When you promote to Silver Tier, the watcher can be upgraded to:
- Auto-process files (no manual intervention)
- Integrate with MCP servers
- Support multiple watchers (Gmail + filesystem)
- Shorter polling interval (10 seconds)
- Priority queue for urgent tasks

## Integration with Skills

The watcher suggests which skill to use based on file type:
- **email_draft_responder.md** → Email files
- **plan_generator.md** → Task files
- **dashboard_updater.md** → Called after processing
- **completion_verifier.md** → Called before moving to Done/

## Security Notes

- Watcher only reads filenames (Bronze Tier safety)
- No file content is processed by watcher
- No external network calls
- All actions logged for audit trail
- State file prevents duplicate processing

## Next Steps

1. **Start the watcher** in a separate terminal
2. **Create test files** in `Needs_Action/`
3. **Process with Claude Code** using suggested prompts
4. **Verify logs** in `Logs/actions.log`
5. **Check Dashboard** is updated after processing
6. **Complete Bronze Tier** requirements

Once all Bronze criteria are met, you can promote to Silver Tier with: `/promote-to-silver`
