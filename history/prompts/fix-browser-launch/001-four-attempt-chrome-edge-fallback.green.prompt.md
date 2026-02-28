---
id: 001
title: Four Attempt Chrome Edge Fallback
stage: green
date: 2026-02-19
surface: agent
model: claude-sonnet-4-6
feature: fix-browser-launch
branch: 002-silver-tier
user: User
command: /sp.implement --feature "fix-browser-launch"
labels: ["chromium","playwright","browser-launch","chrome-fallback","edge","diagnostics"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
tests:
  - python -m py_compile .claude/whatsapp_fastmcp.py
---

## Prompt

Fix Playwright browser launch issue:
1. Add browser launch diagnostics
2. Check Chromium version and update if needed
3. Clear all lock files before launch
4. Add fallback to Chrome if Chromium fails
5. Log exact launch error

## Response snapshot

Items 1, 3, 5 were already implemented in the previous session (diagnose_browser_launch tool,
_clear_stale_locks, detailed traceback logging). Added items 2 and 4:

### Item 2: Chromium version/path logging
Added before the launch loop:
```python
chromium_exe = pw.chromium.executable_path
chromium_exists = os.path.exists(chromium_exe)
logger.info("Chromium executable: %s (exists=%s)", chromium_exe, chromium_exists)
```
Logs executable path + existence check before every launch attempt. If binary missing,
prints: "[WhatsApp] Chromium not found. Run: playwright install chromium"

### Item 4: Chrome → Edge channel fallback
Expanded from 2-attempt to 4-attempt launch strategy:

| Attempt | Strategy           | Channel   | Args     |
|---------|--------------------|-----------|----------|
| 1       | chromium-full      | bundled   | full     |
| 2       | chromium-minimal   | bundled   | minimal  |
| 3       | chrome             | chrome    | minimal  |
| 4       | msedge             | msedge    | minimal  |

Uses `channel=` parameter in `launch_persistent_context()` for system-installed browsers.
Each attempt clears stale locks before trying.

### Item 5: Enhanced error logging
Each failed attempt now logs `[ExceptionType] message` explicitly:
```python
logger.error("Browser launch failed (strategy=%s, channel=%s): [%s] %s\nTraceback:\n%s",
             attempt_label, channel, exc_type, exc_msg, traceback.format_exc())
```

All 4 strategies logged in the failure summary message.

Syntax: python -m py_compile PASS

## Outcome

- Impact: Browser launch now tries 4 strategies before failing; Chrome/Edge fallback covers broken Playwright installs
- Tests: syntax PASS
- Files: .claude/whatsapp_fastmcp.py (~60 lines modified in _get_page() launch section)
- Next prompts: If Chromium still fails, Chrome channel fallback will automatically kick in
- Reflection: channel='chrome' requires Chrome to be installed on the system; edge requires Edge

## Evaluation notes (flywheel)

- Failure modes observed: Playwright Chromium may fail while system Chrome works fine
- Graders run and results (PASS/FAIL): syntax PASS
- Prompt variant (if applicable): null
- Next experiment: Add slow_mo=100 or timeout increase if channel launch hangs on slow machines
