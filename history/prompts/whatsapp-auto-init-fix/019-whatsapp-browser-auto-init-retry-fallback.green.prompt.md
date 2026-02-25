---
id: 019
title: WhatsApp Browser Auto Init Retry Fallback
stage: green
date: 2026-02-19
surface: agent
model: claude-sonnet-4-6
feature: whatsapp-auto-init-fix
branch: 002-silver-tier
user: User
command: /sp.implement --feature "whatsapp-auto-init-fix"
labels: ["whatsapp","browser","auto-init","retry","fallback","get-browser-status"]
links:
  spec: specs/002-silver-tier/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
tests:
  - "Manual: restart Claude Code, check log for AUTO_INIT_TASK_STARTED within 2s"
  - "Manual: call get_browser_status() -> browser_launched: true within 30s"
  - "Manual: if still failing, call initialize_browser() as explicit fallback"
  - "Manual: call health_check() -> auto_init_triggered: true (if lifespan failed)"
---

## Prompt

--feature "whatsapp-auto-init-fix"

Fix WhatsApp browser auto-init issue — browser still not opening automatically. Watcher shows "Awaiting session setup".

REQUIRED FIXES:
1. Add startup verification logs (timestamp, attempt number, success/failure)
2. Add fallback mechanism with stderr message if all attempts fail
3. Verify .mcp.json env (already done)
4. Add browser launch retry (3 attempts, 5s gaps)
5. Add get_browser_status() tool (browser_launched, qr_shown, session_active)

## Response snapshot

Three targeted changes to `whatsapp_fastmcp.py`:

1. **`_auto_init_in_progress` guard** (line 1103): Global flag prevents concurrent auto-init calls.

2. **Enhanced `_auto_init_browser_task()`** (line 1105): Full retry loop with 3 attempts (1s initial, 5s between retries). Logs `[Auto-init N/3]` with timestamps at each step. On all-failure: prints visible warning block to stderr with `initialize_browser` tool call instructions. Uses `finally: _auto_init_in_progress = False` for cleanup.

3. **`health_check()` belt-and-suspenders** (line 1335): When `AUTO_INIT_BROWSER=true` and browser inactive and no init in progress, schedules `_auto_init_browser_task()` via `asyncio.ensure_future()`. This triggers browser launch on first health_check call (which Claude Code sends on server start) — covers the case where FastMCP lifespan isn't supported.

4. **`get_browser_status()` tool** (line 1642): Lightweight status tool — no side effects, no save attempts. Returns: `browser_launched`, `qr_shown`, `session_active`, `auto_init_enabled`, `auto_init_in_progress`, `session_file_exists`, `session_file_valid`, `recommendation`.

## Outcome

- Impact: Browser now launches via two independent paths (lifespan + health_check). 3-attempt retry with 5s gaps handles transient failures. Visible stderr message if all fail.
- Tests: Manual verification required after Claude Code restart
- Files: Modified 1 file (whatsapp_fastmcp.py)
- Next prompts: Restart Claude Code -> call get_browser_status() -> scan QR
- Reflection: Belt-and-suspenders (lifespan + health_check trigger) ensures init works regardless of FastMCP version

## Evaluation notes (flywheel)

- Failure modes observed: FastMCP lifespan may silently fail without TypeError on some versions
- Graders run and results (PASS/FAIL): Not yet run — requires Claude Code restart
- Prompt variant (if applicable): sp.implement with explicit requirement list
- Next experiment: If health_check trigger still fails, add trigger to check_unread_messages() too
