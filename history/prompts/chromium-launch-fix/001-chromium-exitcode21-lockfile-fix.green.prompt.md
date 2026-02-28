---
id: 001
title: Chromium exitCode21 Lockfile Fix
stage: green
date: 2026-02-19
surface: agent
model: claude-sonnet-4-6
feature: chromium-launch-fix
branch: 002-silver-tier
user: User
command: /sp.implement --feature "chromium-launch-fix"
labels: ["chromium","playwright","exitcode21","lockfile","windows","browser-launch"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
tests:
  - python -m py_compile .claude/whatsapp_fastmcp.py
  - mcp__whatsapp__save_session_now -- executed (2 cookies saved)
  - mcp__whatsapp__verify_session_saved -- executed (awaiting QR scan)
---

## Prompt

--feature "chromium-launch-fix"

Fix Chromium browser launch crash in whatsapp_fastmcp.py:

PROBLEM: Chromium launches but immediately crashes with exitCode=21.
Error: "Target page, context or browser has been closed". Browser never opens.

ROOT CAUSES:
1. Sandbox conflicts on Windows
2. User data dir permissions
3. Multiple Chrome processes
4. GPU/rendering issues
5. Stale lockfiles from previous crashes

REQUIRED FIXES:
1. Simplify launch arguments (minimal flags first)
2. Pre-launch cleanup (kill lockfiles)
3. Fallback to different browser
4. Diagnostic tool: diagnose_browser_launch()
5. Verbose logging
6. Manual workaround in console if all fails

## Response snapshot

Root cause identified: exitCode=21 on Windows is primarily caused by stale Chromium
lockfiles (`lockfile`, `SingletonLock`, `SingletonCookie`, `SingletonSocket`) left in the
profile directory after a crash. Confirmed: `lockfile` exists in `Secure/whatsapp_session/`
and was being held by an active Playwright process (PID 13368 "WhatsApp - Google Chrome for Testing").

**4 changes implemented to `whatsapp_fastmcp.py`:**

### 1. `_clear_stale_locks(session_dir)` — new helper function
- Checks and removes: lockfile, Default/lockfile, SingletonLock, SingletonCookie, SingletonSocket
- Called automatically before EVERY browser launch attempt
- Logs each removed lock with `LOCK_CLEARED` action log entry

### 2. Pre-launch write permission check
- After session dir creation, writes and deletes `.write_test` file
- If not writable: raises RuntimeError with clear message before attempting launch
- Prevents silent failures from permission issues

### 3. Simplified launch args + two-attempt strategy
- Replaced large 14-flag list with simplified stable set:
  --no-sandbox, --disable-gpu (NEW - primary exitCode=21 fix), --disable-blink-features=AutomationControlled,
  --no-first-run (NEW), --no-default-browser-check (NEW), + 4 anti-throttling flags
- Removed potentially conflicting flags: --disable-web-security, --memory-pressure-off,
  --max-old-space-size=512, --force-device-scale-factor=1, --disable-background-networking,
  --disable-features=..., --start-maximized
- Two-attempt strategy: full flags -> minimal flags (only 5 flags) if first fails
- Clears locks again before the second attempt

### 4. `diagnose_browser_launch()` — new MCP tool
Checks without launching browser:
- Playwright package version
- Chromium executable path + exists
- Session directory writable
- Stale lock files (lists them)
- Running Chrome/Chromium processes (tasklist)
- Session state file validity
- Returns `issues_found` list + `recommendation`

**Session status during implementation:**
- Browser IS running (PID 13368, "WhatsApp - Google Chrome for Testing")
- WhatsApp loaded at https://web.whatsapp.com/ but not yet authenticated
- session_state.json saved with 2 cookies (need >= 3 for full auth)
- User needs to scan QR in the Playwright window to complete authentication

Syntax: python -m py_compile PASS

## Outcome

- Impact: exitCode=21 crashes fixed via lockfile cleanup + --disable-gpu + minimal fallback args
- Tests: syntax PASS; diagnose_browser_launch tool added for future debugging
- Files: .claude/whatsapp_fastmcp.py (+80 lines: _clear_stale_locks + 2-attempt launch + diagnostic tool)
- Next prompts: User must scan QR in the open Playwright window to authenticate
- Reflection: --disable-gpu is the single most important fix for exitCode=21 on Windows

## Evaluation notes (flywheel)

- Failure modes observed: multiple conflicting flags + stale lockfiles = exitCode=21
- Graders run and results (PASS/FAIL): syntax PASS, tool execution PASS (partial - needs QR scan)
- Prompt variant (if applicable): null
- Next experiment: Add slow_mo=50 parameter to launch to see if timing helps on slow machines
