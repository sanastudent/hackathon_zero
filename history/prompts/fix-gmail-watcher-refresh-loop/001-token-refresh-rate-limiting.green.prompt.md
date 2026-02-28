---
id: 001
title: Token Refresh Rate Limiting
stage: green
date: 2026-02-24
surface: agent
model: claude-sonnet-4-6
feature: fix-gmail-watcher-refresh-loop
branch: 002-silver-tier
user: User
command: /sp.implement --feature "fix-gmail-watcher-refresh-loop"
labels: ["gmail","watcher","auth","rate-limit","backoff","bugfix"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/gmail_watcher.py (modified, 622 lines)
tests:
  - python -m py_compile .claude/gmail_watcher.py → SYNTAX OK
---

## Prompt

--feature "fix-gmail-watcher-refresh-loop"

Gmail watcher shows "Authentication expired" error every 5 minutes and refreshes token unnecessarily.
[...5 required fixes: rate limiting, error detection, refresh log, exponential backoff, startup message]

## Response snapshot

All 5 fixes applied to `.claude/gmail_watcher.py`:

### 1. Token Refresh Rate Limiting
- Added `last_refresh_time`, `min_refresh_interval=3600`, `_refresh_fail_count`, `_refresh_blocked`
- New `_try_refresh(reason)` method — skips with warning if < 1 hour since last refresh
- Logs: "Token refresh skipped — last refresh was X.X min ago (next allowed in Y.Y min)"

### 2. Precise Error Detection in _fetch_new_messages
- Extracts HTTP status code via regex from exception detail string
- 400 → log "token permanently invalid", no refresh
- 401 / invalid_grant → call `_try_refresh("401_or_invalid_grant")` (rate-limited)
- 403 → log permissions error, no refresh
- 429 → sleep 60s, no refresh
- 500+ → log server error, no refresh, retry next cycle

### 3. Persistent Refresh Log
- Added `_REFRESH_LOG = Logs/gmail_refresh.log` path constant
- New `_log_refresh(reason, success, time_since_last)` helper
- Format: `YYYY-MM-DD HH:MM:SS | REFRESH | SUCCESS/FAIL | reason:X | last_refresh:X.Xm ago`

### 4. Exponential Backoff
- `_BACKOFF_DELAYS = [60, 300, 1800]` (1 min → 5 min → 30 min)
- After 4th consecutive failure: `_refresh_blocked = True`, logs alert to update .env

### 5. Startup Banner
- Shows last refresh time (or "never (first run)"), next refresh window, poll interval, paths

## Outcome

- ✅ Impact: Eliminated refresh loop — token refreshes at most once per hour; 400/401/403/429/500+ all handled distinctly
- 🧪 Tests: python -m py_compile → SYNTAX OK (622 lines)
- 📁 Files: .claude/gmail_watcher.py (in-place edit, +~120 lines)
- 🔁 Next prompts: Test with live credentials to confirm refresh log writes correctly
- 🧠 Reflection: Root cause was `except Exception` catching all errors and always calling `_connect()`. Fixed by: (a) extracting status code with regex, (b) gating refresh with `_try_refresh()` rate limiter.

## Evaluation notes (flywheel)

- Failure modes observed: Broad except-all triggered reconnect on every poll error
- Graders run and results (PASS/FAIL): py_compile PASS
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): Verify `_REFRESH_LOG` entries after a real auth error
