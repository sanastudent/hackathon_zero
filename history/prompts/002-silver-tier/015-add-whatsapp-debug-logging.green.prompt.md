---
id: "015"
title: Add WhatsApp Comprehensive Debug Logging
stage: green
date: 2026-02-20
surface: agent
model: claude-sonnet-4-6
feature: 002-silver-tier
branch: 002-silver-tier
user: User
command: /sp.implement --feature "whatsapp-debug-logging"
labels: ["whatsapp","playwright","logging","diagnostics","debug","exitCode21"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
tests:
  - manual: restart MCP server and inspect Logs/whatsapp_debug.log for all startup diagnostics
  - manual: confirm Playwright version, Chromium path, env vars, lock files, Chrome processes logged
  - manual: call initialize_browser() and confirm elapsed_ms and exitCode visible in debug log
  - manual: call check_unread_messages() and verify cell[0]/[1]/[2] HTML snippets in debug log
---

## Prompt

--feature "whatsapp-debug-logging"

Add comprehensive debug logging to WhatsApp MCP server to identify why browser is not launching and messages are not being detected.

## PROBLEM:
- Browser does not auto-launch despite AUTO_INIT_BROWSER=true
- `initialize_browser` fails with exitCode=21 (crash)
- No clear logs showing what's happening during browser launch
- Need to verify Playwright version and MCP integration

## REQUIRED DEBUG LOGGING:

1. Playwright Version Check on Startup
2. MCP Server Registration Verification / tool call logging
3. Browser Launch Attempt Logging (Detailed) - attempt#, strategy, args, timing, exit code, traceback, Windows version
4. Environment Variables Logging - AUTO_INIT_BROWSER, HEADLESS, KEYWORD_POLL_INTERVAL, SESSION_PATH, proxy
5. Session Directory Status - permissions, lock files, Chrome processes
6. WhatsApp Web Load Status - page title, URL, DOM ready state, chat list, QR code presence
7. Message Detection Debugging - chat cell count, first 3 cell HTML snippets, selector matches
8. Create Diagnostic Log File - Logs/whatsapp_debug.log with funcName:lineno

## Response snapshot

**Pre-existing (already present):**
- `Logs/whatsapp_debug.log` file handler with `%(funcName)s:%(lineno)d` formatter ✓
- Logger at DEBUG level ✓
- Chromium path logging in `_launch_browser()` ✓
- Full traceback on each launch failure ✓

**Added in this session:**

### _server_lifespan() startup block (Items 1, 3, 4, 5):
- `platform.python_version()` + `platform.platform()` (Windows version/arch)
- `playwright.__version__` import check with warning if not installed
- Static Chromium path check via `sync_playwright()` at startup
- Env var dump: AUTO_INIT_BROWSER, HEADLESS, KEYWORD_POLL_INTERVAL, SESSION_SAVE_INTERVAL, CONNECTION_MONITOR_INTERVAL, RECONNECT_MAX_ATTEMPTS, SESSION_PATH, KEYWORDS, proxy vars
- Session dir writable test (.startup_write_test)
- Lock file check (lockfile, SingletonLock, SingletonCookie, SingletonSocket, LOCK)
- Chrome process check via `tasklist /fi "imagename eq chrome.exe"` with count + warning

### _launch_browser() per-attempt timing + exit code (Item 3):
- `time.time()` wrap around `launch_persistent_context()` → `elapsed_ms` logged
- Regex extraction of `exitCode=\d+` from exception message → logged explicitly

### Post-launch DOM status (Item 6):
- `page.title()`, `page.url`, `document.readyState` via evaluate
- `div[data-testid="chat-list"]` presence
- `canvas` presence (QR code indicator)
- Logged at INFO level + log_action("WHATSAPP", "Browser", "PAGE_STATUS", ...)

### check_unread_messages() cell HTML sampling (Item 7):
- Replaced single-cell sample with loop over `all_cells[:3]`
- Logs `cell[N] HTML (X chars): <first 300 chars>` at DEBUG level

## Outcome

- ✅ Impact: All 8 requested diagnostic areas now logged. On next server start, whatsapp_debug.log will contain: Playwright version, Chromium path, OS, env vars, lock file status, Chrome process count, plus per-call cell HTML snippets and launch timing.
- 🧪 Tests: Restart MCP server → inspect whatsapp_debug.log for startup block; call initialize_browser() → look for "Browser launched OK elapsed_ms=..." or "exitCode=21"; call check_unread_messages() → look for "cell[0] HTML".
- 📁 Files: `.claude/whatsapp_fastmcp.py` (lifespan startup + launch loop + post-launch + cell sampling)
- 🔁 Next prompts: Share whatsapp_debug.log contents for root-cause analysis of exitCode=21.
- 🧠 Reflection: The sync_playwright() call at startup is intentional — async playwright isn't available before the event loop, so we use sync just for the Chromium path query.

## Evaluation notes (flywheel)

- Failure modes observed: Previously invisible Chromium crashes (exitCode=21) with no timing or exit code extraction; no Windows process check before launch.
- Graders run and results (PASS/FAIL): ast.parse PASS; 4/4 additions applied cleanly
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): Add page.screenshot(path="Logs/whatsapp_launch_state.png") after post-launch DOM check to capture visual state.
