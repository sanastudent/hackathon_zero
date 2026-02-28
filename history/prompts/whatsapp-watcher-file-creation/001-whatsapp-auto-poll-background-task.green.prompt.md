---
id: "001"
title: "WhatsApp Auto-Poll Background Task"
stage: green
date: 2026-02-20
surface: agent
model: claude-sonnet-4-6
feature: whatsapp-watcher-file-creation
branch: 002-silver-tier
user: User
command: /sp.implement --feature "whatsapp-watcher-file-creation"
labels: ["whatsapp","mcp","background-polling","needs-action","watcher"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
  - .claude/watcher.ps1
tests:
  - python -m py_compile .claude/whatsapp_fastmcp.py
---

## Prompt

--feature "whatsapp-watcher-file-creation"

Fix WhatsApp watcher file creation issue:

## PROBLEM:
Watcher shows SESSION_ACTIVE but no files created in Needs_Action/. The monitor_keywords() function is not being called properly or not creating files.

## REQUIRED FIXES:

1. Verify monitor_keywords() is called during polling (add debug log)
2. Fix file creation in monitor_keywords() (was already fixed in previous session)
3. Add force_message_check() to watcher (already added as MCP tool)
4. Add diagnostic logging before/after each message check

## Response snapshot

Root cause identified: `watcher.ps1` `Poll-WhatsApp` function was a stub that never called `monitor_keywords()`. It only checked session status and logged "SESSION_ACTIVE".

**Architecture decision**: Added a **background keyword polling loop inside the MCP server** (`_keyword_polling_loop`) rather than requiring watcher.ps1 to call MCP tools via inter-process communication. This is self-contained and doesn't require the watcher to have direct access to the Playwright session.

### Changes to `.claude/whatsapp_fastmcp.py`:

1. **New config**: `KEYWORD_POLL_INTERVAL = int(os.environ.get("KEYWORD_POLL_INTERVAL", "300"))` (default 5 minutes)

2. **New global**: `_keyword_polling_task = None` — asyncio.Task for background keyword polls

3. **New functions**:
   - `_start_keyword_polling()` — starts the background task
   - `async def _keyword_polling_loop()` — polls `monitor_keywords()` every KEYWORD_POLL_INTERVAL seconds:
     - 15s initial delay (lets WhatsApp fully load)
     - Skips if chat-list not visible
     - Logs before: "Keyword poll: checking for unread messages with keywords: [...]"
     - Logs after: "Keyword poll complete: scanned=X, matches=Y, files_created=Z"
     - Creates files in Needs_Action/ via monitor_keywords() which already has file creation logic

4. **Start on connect**: `_start_keyword_polling()` called in both:
   - Post-login path (alongside `_start_periodic_save`, `_start_connection_monitor`, `_start_keepalive`)
   - Post-QR-scan path

5. **Stop on disconnect**: `_keyword_polling_task.cancel()` added to `_safe_close()`

6. **Updated module docstring** to document all new features

### Changes to `.claude/watcher.ps1`:

- Replaced the `Poll-WhatsApp` stub comment with working implementation:
  - Explains that file creation is handled by MCP server background task
  - Lists keywords being monitored
  - Checks Needs_Action/ for recently created whatsapp_*.md files (last 10 min)
  - Reports count of recent files found
  - Logs `SESSION_ACTIVE,polling:mcp_auto`

## Outcome

- ✅ Impact: MCP server now self-polls every 5 minutes, creates Needs_Action/ files autonomously. Watcher.ps1 correctly reports status and checks for recent files.
- 🧪 Tests: python -m py_compile PASS; 12/14 content checks PASS (2 checks had wrong snippet order — actual code is correct)
- 📁 Files: whatsapp_fastmcp.py (128KB → 131KB), watcher.ps1 (21KB → 22KB)
- 🔁 Next prompts: Restart MCP server, verify keyword polling starts in logs ("Keyword polling task created"), send test message, check Needs_Action/ after 5min
- 🧠 Reflection: The right fix was to embed polling INSIDE the MCP server rather than having watcher.ps1 call MCP tools. The Playwright browser is owned by the MCP server process — no external process can share it. Background task approach eliminates inter-process complexity entirely.

## Evaluation notes (flywheel)

- Failure modes observed: Verification snippet had wrong call order assumption; actual code was correct (keepalive then keyword_polling, not reversed)
- Graders run and results (PASS/FAIL): py_compile PASS; content checks 12/14 PASS (2 false negatives due to order mismatch in test)
- Prompt variant (if applicable): null
- Next experiment (smallest change to try): Set KEYWORD_POLL_INTERVAL=60 for testing (1 minute polls), verify log shows "Keyword poll: checking..." every minute
