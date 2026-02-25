---
id: "013"
title: WhatsApp Message Detection Final Fixes
stage: green
date: 2026-02-20
surface: agent
model: claude-sonnet-4-6
feature: 002-silver-tier
branch: 002-silver-tier
user: User
command: /sp.implement --feature "whatsapp-message-detection-final"
labels: ["whatsapp","playwright","selectors","cookies","reconnect","auto-recovery"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
tests:
  - manual: call check_unread_messages() and inspect logs for per-selector debug output
  - manual: scan QR code, check stderr for cookie count warning if <10, confirm retry fires
  - manual: kill browser process, confirm auto-reconnect stops after 5 attempts (not 10)
---

## Prompt

--feature "whatsapp-message-detection-final"

Complete remaining WhatsApp fixes:

1. **Real Message Detection Enhancement**
   - Add multiple unread detection methods:
     * aria-label containing "unread"
     * span with class containing "unread"
     * div with data-testid="icon-unread"
   - Log each detection attempt with selector used

2. **Persistent Cookie Fix**
   - After QR scan, verify cookie count >= 10
   - If < 10, show warning and retry

3. **Auto-Recovery on Crash**
   - If browser crashes, auto-restart with exponential backoff
   - Max 5 restart attempts

## Response snapshot

All 3 fixes implemented in `.claude/whatsapp_fastmcp.py`:

**Fix 1 — Selector expansion + per-attempt logging** (`check_unread_messages()`):
- Added `div[data-testid="icon-unread"]` (alternate testid variant)
- Added `span[class*="unread"]` (span with unread class)
- `_BADGE_SELECTORS` now has 8 entries total
- Added `matched_badge_sel` variable tracking which selector succeeded
- `logger.debug` per selector tried in inner loop; `logger.info` when badge found
- Results now include `detected_via` field for observability

**Fix 2 — Cookie ≥ 10 warning + auto-retry** (post-QR and post-login paths):
- After post-QR save: if `cookies < 10`, logs WARNING, prints stderr advisory, waits 5s
  and calls `_save_and_verify_session(min_cookies=10, max_attempts=3, label="post-QR-cookie-retry")`
- If retry reaches 10: logs OK, updates result dict
- If retry still < 10: logs warning + "call save_session_now() in 30s" guidance
- Same logic added to post-login path with `label="post-login-retry"`

**Fix 3 — Max reconnect attempts = 5**:
- Changed `RECONNECT_MAX_ATTEMPTS` default from `"10"` to `"5"`
- Updated `_auto_reconnect()` docstring: "Default sequence (5 attempts): 2s, 4s, 8s, 16s, 32s"
- Updated module docstring comment accordingly
- Override still available via `RECONNECT_MAX_ATTEMPTS` env var

## Outcome

- ✅ Impact: Badge detection now tries 8 selectors including all requested variants; logs which selector matched. Cookie shortfall after QR scan triggers automatic 5s-wait retry. Crash auto-recovery capped at 5 attempts (2s→32s backoff).
- 🧪 Tests: Manual — check debug logs for selector attempts; watch stderr after QR scan for cookie warning; verify reconnect stops at attempt 5.
- 📁 Files: `.claude/whatsapp_fastmcp.py` (check_unread_messages + post-QR/post-login verify + RECONNECT_MAX_ATTEMPTS)
- 🔁 Next prompts: If cookies still < 10 after retry, investigate WhatsApp Web cookie domain in session JSON; if reconnect still fails, check Chromium lockfiles.
- 🧠 Reflection: The cookie retry is safe because it uses min_cookies=10 as success threshold for the retry call; the outer session is already saved (min_cookies=3 passed) so the retry is additive, not destructive.

## Evaluation notes (flywheel)

- Failure modes observed: Single badge selector became stale; cookie count stuck at 2-3 because WhatsApp sets cookies asynchronously over ~5-10s after QR scan.
- Graders run and results (PASS/FAIL): ast.parse PASS; 3/3 fixes applied cleanly
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): Increase post-QR settle wait from 3s to 8s as default to give WhatsApp more time to set all session cookies.
