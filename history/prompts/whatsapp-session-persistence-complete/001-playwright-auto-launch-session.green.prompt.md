---
id: 001
title: Playwright Auto Launch Session Persistence
stage: green
date: 2026-02-19
surface: agent
model: claude-sonnet-4-6
feature: whatsapp-session-persistence-complete
branch: 002-silver-tier
user: User
command: /sp.implement --feature "whatsapp-session-persistence-complete"
labels: ["whatsapp","session","playwright","auto-launch","watcher"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/setup_whatsapp.ps1
  - .claude/watcher.ps1
  - .claude/whatsapp_fastmcp.py
tests:
  - python -m py_compile .claude/whatsapp_fastmcp.py
  - PSParser::Tokenize(.claude/setup_whatsapp.ps1) -- OK
  - PSParser::Tokenize(.claude/watcher.ps1) -- OK
---

## Prompt

--feature "whatsapp-session-persistence-complete"

Fix WhatsApp session persistence with these requirements:

## PROBLEM:
User is opening Chrome manually with "start chrome https://web.whatsapp.com" -- this is NOT the Playwright browser. Session never saves.

## REQUIRED FIXES:

1. Ensure Playwright browser launches automatically
2. Persist session across watcher restarts
3. Auto-reconnect on watcher restart
4. Keep session alive while watcher runs
5. Add clear console messages (session active / no session / restored)
6. Remove dependency on manual Chrome

## SUCCESS CRITERIA:
- Playwright browser opens automatically on first run
- After QR scan, session saves permanently
- Watcher restart -> session loads automatically
- No manual Chrome commands needed
- Session stays active as long as watcher runs

## Response snapshot

Root cause identified: `setup_whatsapp.ps1` was NOT setting `AUTO_INIT_BROWSER=true`, so
when run standalone the server started but the browser never launched (lazy-init requires
a tool call). User then opened regular Chrome as a workaround, which cannot interact with
Playwright's session storage.

Three targeted fixes implemented:

### 1. `.claude/setup_whatsapp.ps1`
- Added all required env vars before `python $ServerScript`:
  `AUTO_INIT_BROWSER=true`, `SESSION_PATH`, `HEADLESS`, `PYTHONUNBUFFERED`,
  `CONNECTION_MONITOR_INTERVAL=30`, `KEEPALIVE_INTERVAL=10`, `SESSION_SAVE_INTERVAL=120`,
  `RECONNECT_BASE_DELAY=2`, `RECONNECT_MAX_DELAY=60`, `RECONNECT_MAX_ATTEMPTS=10`
- Added prominent WARNING block (if no session) telling user NOT to open regular Chrome
- Added `[WhatsApp] Launching Playwright browser for WhatsApp...` log line

### 2. `.claude/watcher.ps1`
- Added `Get-WhatsAppSessionStatus` helper function that checks session_state.json validity
  (file existence, size > 100 bytes, JSON parseable, >= 3 WhatsApp cookies)
- Replaced generic "Awaiting session setup" in `Poll-WhatsApp` with:
  - If session valid: "[WhatsApp] Session active: X cookies, Xh old"
  - If no session: "[WhatsApp] No active session: reason" + setup instructions
- Added startup WhatsApp status block after `Log-Action "START"`:
  - If valid: "[WhatsApp] Session active -- using Playwright browser"
  - If not: "[WhatsApp] No session -- launching Playwright browser for QR scan"

### 3. `.claude/whatsapp_fastmcp.py`
- Added startup status print to stderr in `_server_lifespan()` before auto-init check:
  - If has_session: "[WhatsApp] WhatsApp session active -- using Playwright browser"
                    "[WhatsApp] Session restored from previous login -- no QR scan needed"
  - If no session: "[WhatsApp] No session -- launching Playwright browser for QR scan"
                   "[WhatsApp] IMPORTANT: Scan QR in the Playwright window that opens"
                   "[WhatsApp] Do NOT use 'start chrome'"

All files pass syntax validation (py_compile + PSParser::Tokenize).

## Outcome

- Impact: User will no longer open regular Chrome manually; Playwright auto-launches with clear guidance
- Tests: Syntax checks pass; manual verification: run setup_whatsapp.ps1, confirm Playwright window opens
- Files: 3 files modified (.claude/setup_whatsapp.ps1, .claude/watcher.ps1, .claude/whatsapp_fastmcp.py)
- Next prompts: Test complete flow: run setup_whatsapp.ps1 -> Playwright opens -> scan QR -> verify session_state.json
- Reflection: The issue was a missing env var (AUTO_INIT_BROWSER=true) in the standalone launch script

## Evaluation notes (flywheel)

- Failure modes observed: setup_whatsapp.ps1 missing AUTO_INIT_BROWSER=true; no user guidance about Playwright vs Chrome
- Graders run and results (PASS/FAIL): syntax PASS x3
- Prompt variant (if applicable): null
- Next experiment: Add a session health check tool call to setup_whatsapp.ps1 after startup to confirm session
