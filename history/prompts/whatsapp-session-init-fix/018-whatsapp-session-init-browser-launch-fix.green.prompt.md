---
id: 018
title: WhatsApp Session Init Browser Launch Fix
stage: green
date: 2026-02-19
surface: agent
model: claude-sonnet-4-6
feature: whatsapp-session-init-fix
branch: 002-silver-tier
user: User
command: /sp.implement --feature "whatsapp-session-init-fix"
labels: ["whatsapp","session","browser-init","mcp","fix","auto-init","sigint"]
links:
  spec: specs/002-silver-tier/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
  - .mcp.json
tests:
  - "Manual: restart MCP server, check log for AUTO_INIT_STARTING entry"
  - "Manual: confirm Chromium window opens within 2 seconds of server start"
  - "Manual: scan QR code, call verify_session_saved() -> is_valid: true"
  - "Manual: call initialize_browser() tool -> status: ok, whatsapp_loaded: true"
  - "Manual: Ctrl+C server, check log for SHUTDOWN_SAVE_SCHEDULED"
---

## Prompt

--feature "whatsapp-session-init-fix"

Fix WhatsApp session initialization with these requirements:

ROOT CAUSE IDENTIFIED: Browser never launches because _get_page() is lazy-initialized and never called. WhatsApp server times out after 2 minutes with no WebSocket connection.

REQUIRED FIXES:
1. Add initialize_browser tool (explicit MCP tool to trigger _get_page())
2. Add auto-initialize on server start (AUTO_INIT_BROWSER=true env var)
3. Fix SIGINT handler to save session (current handler fails with running event loop)
4. Add connection verification logging
5. Update .mcp.json with env vars
6. Add startup verification logs

SUCCESS CRITERIA: Browser opens automatically, QR appears, session_state.json created after scan.

## Response snapshot

Implemented all 6 fixes to `.claude/whatsapp_fastmcp.py` and `.mcp.json`:

1. **AUTO_INIT_BROWSER config** (line 149): `AUTO_INIT_BROWSER = os.environ.get("AUTO_INIT_BROWSER", "false").lower() == "true"`

2. **`_auto_init_browser_task()`** (line 1103): Async background task that waits 1s then calls `_get_page()`. Logs AUTO_INIT_STARTING/OK/FAIL to actions.log.

3. **`_server_lifespan()` + FastMCP lifespan** (line 1189): AsyncContextManager registered with `FastMCP("whatsapp", lifespan=_server_lifespan)`. On startup: schedules auto-init task if `AUTO_INIT_BROWSER=true`. On shutdown: calls `_safe_close()` for session save. Backwards-compatible via try/except TypeError.

4. **`initialize_browser()` MCP tool** (line 1572): Explicit tool that calls `_get_page()`, checks page responsiveness, verifies chat-list presence, returns status with human-readable message.

5. **Fixed `_handle_shutdown()`** (line 1907): Detects running event loop, uses `asyncio.ensure_future(_safe_close())` instead of `run_until_complete()` (which raises RuntimeError in running loop).

6. **`.mcp.json` updated**: Added `AUTO_INIT_BROWSER: "true"` plus all tunable env vars (CONNECTION_MONITOR_INTERVAL, KEEPALIVE_INTERVAL, SESSION_SAVE_INTERVAL, RECONNECT_*).

## Outcome

- Impact: Browser will now launch automatically 1 second after MCP server start. QR code will appear in Chromium window. After scan, session_state.json saved. 2-minute deactivation issue resolved (WebSocket established immediately).
- Tests: Manual verification required — restart Claude Code to reload MCP server
- Files: Modified 2 files (whatsapp_fastmcp.py, .mcp.json)
- Next prompts: Restart Claude Code -> observe Chromium opening -> scan QR -> call verify_session_saved()
- Reflection: Root fix is AUTO_INIT_BROWSER + lifespan; initialize_browser tool provides manual fallback

## Evaluation notes (flywheel)

- Failure modes observed: FastMCP lifespan may not be supported in older mcp[cli] versions — try/except handles this, falls back to lazy init with user warning
- Graders run and results (PASS/FAIL): Not yet run — requires Claude Code restart to test
- Prompt variant (if applicable): sp.implement with explicit requirement list
- Next experiment: If lifespan not supported, upgrade mcp package or use initialize_browser tool explicitly
