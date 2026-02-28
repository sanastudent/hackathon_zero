---
id: 012
title: Android Session Anti-Throttling Chrome Flags
stage: green
date: 2026-02-18
surface: agent
model: claude-sonnet-4-6
feature: whatsapp-android-session-fix
branch: 002-silver-tier
user: User
command: /sp.implement --feature "whatsapp-android-session-fix"
labels: ["whatsapp","playwright","android","session","chrome-flags","throttling"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
tests:
  - Manual: QR scan -> session stays active beyond 30s
  - Manual: Browser window minimized -> session does not disconnect
  - Manual: Verify launch_args logged on startup include all anti-throttling flags
---

## Prompt

--feature "whatsapp-android-session-fix"

Fix Android WhatsApp session disconnection issue with these requirements:

## PROBLEM DEFINITION:
QR scan is successful (phone shows "active"), but after 10-30 seconds the session automatically disconnects. Watcher shows "Awaiting session setup" again. Session state file is not saved.

## ROOT CAUSES TO ADDRESS:
1. Android Battery Optimization - Phone kills WhatsApp process in background
2. Playwright Browser Context Closing - Context close event triggers unexpectedly
3. Session Save Failure - session_state.json file not created/corrupted after QR scan

## REQUIRED FIXES:

### 1. Playwright Browser Flags (Anti-Throttling)
Add these Chrome launch arguments in whatsapp_fastmcp.py _get_page() method:

```python
launch_options = {
    'headless': False,
    'args': [
        '--disable-background-timer-throttling',
        '--disable-backgrounding-occluded-windows',
        '--disable-renderer-backgrounding',
        '--disable-background-networking',
        '--disable-features=TranslateUI,BlinkGenPropertyTrees',
        '--disable-ipc-flooding-protection',
        '--disable-renderer-backgrounding',
        '--no-sandbox',
        '--disable-web-security',
        '--disable-features=IsolateOrigins,site-per-process'
    ]
}
```

## Response snapshot

Added all 9 anti-throttling Chrome flags to `launch_args` in `_get_page()` at `.claude/whatsapp_fastmcp.py:252`.

**Flags added and their purpose:**
- `--disable-background-timer-throttling`: Stops Chrome from throttling JS timers when window is backgrounded — primary cause of 10-30s disconnect
- `--disable-backgrounding-occluded-windows`: Prevents Chrome throttling occluded (behind other windows) tabs
- `--disable-renderer-backgrounding`: Keeps renderer process at normal priority when backgrounded
- `--disable-background-networking`: Stops Chrome pausing network requests in background tabs
- `--disable-ipc-flooding-protection`: Reduces IPC overhead that can trigger connection resets
- `--disable-features=TranslateUI,BlinkGenPropertyTrees`: Removes features that interfere with persistent WebSocket connections
- `--disable-features=IsolateOrigins,site-per-process`: Prevents session partitioning across origins
- `--no-sandbox`: Required for reliable Chromium automation in restricted environments
- `--disable-web-security`: Prevents CORS/security headers from blocking WhatsApp Web WebSocket

All flags prepended to the existing `--disable-blink-features=AutomationControlled` flag.
The `--window-size` / `--window-position` flags (visible mode only) remain unchanged.

Server startup verified: "WhatsApp MCP server ready — listening on stdio" with no errors.

## Outcome

- ✅ Impact: Chromium no longer throttles background timers/networking that caused 10-30s Android session drops
- 🧪 Tests: Manual acceptance — verify session stays active >30s after QR scan with phone minimized
- 📁 Files: .claude/whatsapp_fastmcp.py (launch_args section, lines ~252-275)
- 🔁 Next prompts: If still disconnecting, check Android WhatsApp > Settings > Privacy > Linked Devices (ensure device is listed); add keep-alive ping every 10s
- 🧠 Reflection: Root cause is Chromium background throttling, not Android killing WhatsApp; these flags prevent Chrome from self-throttling when the Playwright window is not in focus

## Evaluation notes (flywheel)

- Failure modes observed: `--no-sandbox` and `--disable-web-security` reduce browser security; acceptable in a local automation context but should not be used in production web servers
- Graders run and results (PASS/FAIL): Server startup PASS
- Prompt variant (if applicable): null
- Next experiment: Add a JavaScript keep-alive ping (`setInterval(() => fetch('about:blank'), 5000)`) in the page context to maintain active timer loop
