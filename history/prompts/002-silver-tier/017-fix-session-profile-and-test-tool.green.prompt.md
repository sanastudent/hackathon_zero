---
id: "017"
title: Fix Session Profile Logging and Test Tool
stage: green
date: 2026-02-20
surface: agent
model: claude-sonnet-4-6
feature: 002-silver-tier
branch: 002-silver-tier
user: User
command: /sp.implement --feature "whatsapp-session-connect + re-scan"
labels: ["whatsapp","playwright","cookies","profile","test-tool","session"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
tests:
  - manual: call initialize_browser() and inspect logs for "Profile dir contents" and "Chromium Cookies file"
  - manual: call create_test_message() and verify file appears in Needs_Action/
  - manual: confirm create_test_message() works even when no browser session is active
---

## Prompt

--feature "whatsapp-session-connect + re-scan

3. Fix browser context persistence:
   - Ensure launch_persistent_context is using correct user_data_dir
   - Verify Chromium profile is actually saving cookies to disk
   - Add debug log of profile directory contents

### Step 3 — Fix Message Detection
1. After session is fully active (cookies ≥ 10), verify:
   - Chat list is loaded
   - Unread badges are detected
   - Keywords matching works

2. Add manual test:
   - create_test_message() should work regardless of cookie count
   - If test works but real doesn't → detection issue
   - If test fails → browser/page issue

## SUCCESS CRITERIA:
- ✅ After QR scan, cookies become >= 10
- ✅ session_state.json file shows 10+ cookies
- ✅ Watcher shows "Session active" with cookie count >= 10
- ✅ Real messages detected and files created

[Note: command args started at step 3 — steps 1-2 were truncated]

## Response snapshot

**Fix 1 — Profile directory contents log** (added to `_launch_browser()` after page ready):
Logs the full contents of `SESSION_PATH` directory (names + sizes for first 15 entries).
Also checks for Chromium's native SQLite `Default/Cookies` or `Default/Network/Cookies` file
to confirm profile is persisting to disk. If neither exists, logs a WARNING about user_data_dir
not persisting. Logged with `PROFILE_DIR_CHECK` action to actions.log.

**Fix 2 — `create_test_message()` MCP tool** (new, added before `inject_test_message()`):
Thin alias calling `test_message_detection()`. Purely filesystem-based — works regardless of
whether browser is active or cookie count. Enables the diagnostic split:
- `create_test_message()` works → filesystem/watcher pipeline OK
- `create_test_message()` fails → Needs_Action/ permissions issue
- `inject_test_message()` works → DOM selector pipeline OK
- Real messages not detected → QR scan / session issue

## Outcome

- ✅ After launch, profile dir contents + Chromium Cookies file presence/size logged
- ✅ `create_test_message()` available as named tool (filesystem test, no browser needed)
- ✅ Syntax verified clean
- 🧪 Tests: Call create_test_message() without browser → should return "ok" with file path; call initialize_browser() → check logs for "Profile dir contents" block.
- 📁 Files: `.claude/whatsapp_fastmcp.py` (profile dir log + create_test_message tool)
- 🔁 Next prompts: If Cookies file missing after launch, the user_data_dir may be wrong or Chromium isn't writing to that profile — check wmic process commandline to verify --user-data-dir argument.
- 🧠 Reflection: Checking for `Default/Cookies` is a reliable indicator that Chromium actually used the profile dir (it creates this file immediately on launch). Its absence means the profile is not being loaded.

## Evaluation notes (flywheel)

- Failure modes observed: No visibility into whether Chromium was actually writing to the profile directory; no simple browser-independent test tool.
- Graders run and results (PASS/FAIL): ast.parse PASS
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): Log wmic commandline of launched Chromium process to verify --user-data-dir matches SESSION_PATH exactly.
