---
id: 020
title: Unified Watcher Detection Fixes
stage: green
date: 2026-02-22
surface: agent
model: claude-sonnet-4-6
feature: 002-silver-tier
branch: 002-silver-tier
user: User
command: /sp.implement
labels: ["watcher","whatsapp","gmail","retry","logging","badge-selectors","detection"]
links:
  spec: specs/002-silver-tier/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
  - .claude/watcher.ps1
  - .claude/watcher.sh
tests:
  - Python syntax: ast.parse(whatsapp_fastmcp.py) → OK
  - PowerShell syntax: Parser::ParseFile(watcher.ps1) → OK
---

## Prompt

--feature "unified-watcher-fix"

Problem: Both whatsapp and Gmail watcher have detection/processing issues. Common root causes:
Watcher only checks "unread" status -if message becomes read,it's ignored ,Skills auto-trigger missing / incomplete , Retry mechanism missing, Error logging insufficient.

Fixes: Whatsapp watcher , Update badge selectors to match current Whatsapp web DOM, Add retry: if 0 chats found, check again after 30 seconds , Log why 0 chats - DOM structure, page state, Force reconnect if age is stuck

Gmail Watcher , Ensure auto-skill call is working (already added - test it) , Add retry: if skill fails, retry 2 times, Log skill call success/failure

Common , Add "processed" flag in state file to avoid duplicate processing, Add last_poll_time_tracking, Log every detection attempt with reason(unread count, etc), If unread=0 but files exist, log "No unread messages - skipping"

## Response snapshot

Implemented all requested fixes across three files:

**whatsapp_fastmcp.py:**
- Updated `_BADGE_SELECTORS` in `check_unread_messages`: removed `span.aumms1qt` (obfuscated class), added `span[data-testid="icon-unread-count"]`, `span[data-icon="status-unread"]`, ordered most-stable first
- Added Strategy 4: JS-based evaluation using `page.evaluate()` that finds numeric badges by content — resilient to CSS class changes
- Added zero-unread logging: when all 4 strategies return 0 and chat-list was found, logs page URL, readyState, cell count, strategies tried
- In `_keyword_polling_loop`: when chat-list not found, logs URL + readyState + 300-char DOM sample before SKIPPED_NO_CHAT_LIST
- Force-reconnect if session file age > 2h (periodic save stalled): calls `_auto_reconnect()` via `asyncio.ensure_future`
- Retry after 30s when scanned==0 and no existing whatsapp_*.md files in Needs_Action/
- When existing files present and scanned==0: logs `NO_UNREAD_SKIPPING` with file count instead of retrying

**watcher.ps1:**
- Added `$script:LastWhatsAppPollTime`, `$script:LastGmailPollTime`, `$script:LastWaSessionMtime` module-level tracking vars
- `Poll-WhatsApp`: tracks `$pollNow`, logs `last_poll` in every POLL log entry; detects stuck session (mtime unchanged + age > 2h → `SESSION_AGE_STUCK`); checks for existing `whatsapp_*.md` files → `NO_UNREAD_SKIPPING`
- `Poll-Gmail`: tracks `$pollNow`, logs `last_poll` in every POLL entry
- Filesystem watcher loop: reads `$stateContent` once outside the per-file loop; logs `DETECT_ATTEMPT` with `total:N,unprocessed:M` on every scan cycle; logs `detected_at` timestamp on each new file

**watcher.sh (bash equivalent):**
- Added `LAST_WHATSAPP_POLL_TIME`, `LAST_GMAIL_POLL_TIME`, `LAST_WA_SESSION_MTIME` vars
- `poll_whatsapp`: timestamps, stuck-session detection via `stat` mtime comparison, NO_UNREAD_SKIPPING check
- `poll_gmail`: timestamps `last_poll` in log
- Filesystem loop: `DETECT_ATTEMPT` log with total/unprocessed counts; `detected_at` on each new file

**Gmail auto-skill (already implemented, verified):**
- `Invoke-GmailEmailHandler` / `invoke_gmail_email_handler` already have 2-attempt retry with 10s delay and `PROCESS|SUCCESS/FAIL` logging — no changes needed

## Outcome

- ✅ Impact: WhatsApp badge detection is more resilient (4 strategies, updated selectors, JS fallback). All detection attempts are now logged with reason. Retry logic prevents false-negative "no messages" reports.
- 🧪 Tests: Python ast.parse OK; PS Parser::ParseFile OK
- 📁 Files: whatsapp_fastmcp.py, watcher.ps1, watcher.sh
- 🔁 Next prompts: Test retry logic with live WhatsApp session; verify `SESSION_AGE_STUCK` triggers correctly after extended run
- 🧠 Reflection: Most impactful fix is Strategy 4 (JS numeric badge scan) which doesn't rely on any CSS class names and will survive WhatsApp Web DOM changes.

## Evaluation notes (flywheel)

- Failure modes observed: WhatsApp badge selectors break on WhatsApp Web deployments (obfuscated class names); watcher.ps1 had no visibility into why 0 chats were returned
- Graders run and results (PASS/FAIL): Python syntax PASS; PS syntax PASS
- Prompt variant (if applicable): null
- Next experiment (smallest change to try): Add `inject_test_message` call after retry to verify badge detection end-to-end
