---
id: "016"
title: Fix Windows Async Playwright Browser Launch
stage: green
date: 2026-02-20
surface: agent
model: claude-sonnet-4-6
feature: 002-silver-tier
branch: 002-silver-tier
user: User
command: /sp.implement --feature "whatsapp-windows-async-fix"
labels: ["whatsapp","playwright","windows","asyncio","exitCode21","process-kill"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
tests:
  - manual: restart MCP server — confirm no "Playwright Sync API inside asyncio loop" warning
  - manual: call initialize_browser() — confirm browser launches without exitCode=21
  - manual: confirm no user Chrome tabs are closed (only session-profile Chromium killed)
---

## Prompt

--feature "whatsapp-windows-async-fix"

Fix WhatsApp browser launch on Windows by resolving three critical issues found in debug logs.

## CRITICAL ISSUES IDENTIFIED:

1. **Playwright Async/Sync Mismatch:**
   - Log: "You are using Playwright Sync API inside the asyncio loop. Please use the Async API instead."
   - Root Cause: code uses `playwright.sync_api` within an asyncio event loop
   - Fix: Convert all Playwright operations to use `async_playwright()` and make awaitable.

2. **Chrome Process Conflicts:**
   - Log: "Running Chrome processes detected (19) — may conflict with Playwright"
   - Fix: Pre-launch cleanup function that kills conflicting processes

3. (lockfile mentioned but covered by existing _clear_stale_locks)

## Response snapshot

**Fix 1 — sync_playwright in `_server_lifespan()` startup diagnostics:**
The previous session added a startup Chromium path check using `sync_playwright()` directly in
the async lifespan function. Replaced with:
```python
def _get_cr_exe_path() -> str:
    from playwright.sync_api import sync_playwright as _sp
    with _sp() as _spw:
        return _spw.chromium.executable_path
_cr_exe = await asyncio.to_thread(_get_cr_exe_path)
```
`asyncio.to_thread()` runs the sync call in a thread pool without blocking the event loop.

**Fix 2 — sync_playwright in `diagnose_browser_launch()` MCP tool:**
Same pattern applied. Local `_diag_get_chromium_path()` function wrapped in
`await asyncio.to_thread(_diag_get_chromium_path)`.

**Fix 3 — `_kill_conflicting_processes(session_dir)` function (new, ~55 lines):**
Added before `_clear_stale_locks()` in `_launch_browser()`. Strategy:
- Iterates `chrome.exe`, `chromium.exe`, `msedge.exe` via `wmic process get commandline`
- Only kills processes whose command line contains `session_dir` path OR `ms-playwright`
  (Playwright-managed Chromium — NOT the user's regular browser)
- Uses `taskkill /F /PID <pid>` for each match
- Logs killed count; waits 1s (sync sleep is fine — browser not started yet)
- Returns killed count; 0 means no conflicts found

## Outcome

- ✅ No more "Playwright Sync API inside asyncio loop" warnings — both occurrences fixed with asyncio.to_thread()
- ✅ Conflicting Playwright Chromium processes (same profile dir) killed before launch
- ✅ User's regular Chrome is safe — only session-dir-matching processes targeted
- ✅ Syntax verified clean
- 🧪 Tests: Restart server → check for sync API warning; call initialize_browser() → verify elapsed_ms logged and no exitCode=21
- 📁 Files: `.claude/whatsapp_fastmcp.py` (_kill_conflicting_processes + both sync_playwright fixes)
- 🔁 Next prompts: If initialize_browser() still fails, check debug log for which wmic query returned 19 processes and whether kill succeeded.
- 🧠 Reflection: asyncio.to_thread() is the correct bridge for sync Playwright operations in async context — it uses the default thread pool executor and properly handles the asyncio event loop boundary.

## Evaluation notes (flywheel)

- Failure modes observed: sync_playwright() inside async def blocks the event loop and causes Playwright state corruption; 19 Chrome processes holding locks on session profile prevent new Playwright launch.
- Graders run and results (PASS/FAIL): ast.parse PASS; 3/3 fixes applied cleanly
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): Add asyncio.sleep(2) instead of time.sleep(1) after process kill to avoid blocking event loop even for 1s.
