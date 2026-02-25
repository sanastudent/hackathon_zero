---
id: 022
title: Watcher Detection Root Cause Analysis
stage: misc
date: 2026-02-22
surface: agent
model: claude-sonnet-4-6
feature: 002-silver-tier
branch: 002-silver-tier
user: User
command: /sp.analyze
labels: ["analysis","watcher","gmail","whatsapp","detection","root-cause","diagnostics"]
links:
  spec: specs/002-silver-tier/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - Logs/actions.log (read-only analysis)
  - Logs/whatsapp_debug.log (read-only analysis)
  - .claude/watcher.ps1 (read-only analysis)
  - .claude/whatsapp_fastmcp.py (read-only analysis)
tests:
  - Read-only analysis — no code changes made
---

## Prompt

--scope "watcher-detection-issue"

## PROBLEM:
Gmail watcher and WhatsApp watcher are not detecting incoming messages/emails despite:
- MCP servers configured
- Credentials present (Gmail connected, WhatsApp partial session)
- Watchers running and polling
- Health check shows no critical errors

## ANALYSIS SCOPE:

### 1. Gmail Watcher Analysis
- Check Gmail API call logs: Is `users.messages.list(q='is:unread')` returning results?
- Log the exact API response for last 5 polls
- Verify OAuth scopes include `https://mail.google.com/` (full access)
- Check if emails are being marked as read before watcher polls
- Test with known unread email ID

### 2. WhatsApp Watcher Analysis
- Browser state: Is chat list loaded? (current logs show "chat-list not loaded")
- Cookie analysis: Why only 2 cookies? What's missing?
- DOM structure: Current WhatsApp Web selectors -- do they match?
- Force reconnect test: Does `force_session_reset()` fix it?
- Manual test: Can we inject a test message and detect it?

### 3. Common Issues
- Are selectors still valid? (WhatsApp changes DOM frequently)
- Is there any error in watcher logs that we missed?

## REQUIRED OUTPUT:
A. Timeline Analysis, B. Root Cause Hypothesis, C. Evidence, D. Actionable Fixes (P1/P2/P3), E. Verification Steps

## Response snapshot

### A. Timeline Analysis

Last 10 WhatsApp polls: ALL show "Keyword poll skipped: no active browser" (19:59, 20:04, 20:09, 20:14 on Feb 22). The `_keyword_polling_loop` fires every 300s but `_browser` is None throughout.

Last 10 Gmail polls: ALL from Feb 16 showing `SKIPPED_NO_CREDENTIALS`. Since credentials were added, no `POLL|Gmail` entries appear in recent actions.log -- watcher.ps1 is not currently running.

### B. Root Cause Hypothesis

1. [P1 -- CONFIRMED] Gmail `Poll-Gmail` is a placeholder stub (watcher.ps1:198-214). Comment says "=== MCP INTEGRATION POINT ===" -- code logs `READY_NO_MCP_CALL` and returns without calling any API. Zero emails can ever be detected.

2. [P1 -- CONFIRMED] WhatsApp browser never auto-initializes. `AUTO_INIT_BROWSER` defaults to `false` (whatsapp_fastmcp.py:174). `_browser = None` at all times unless `initialize_browser()` is explicitly called. Entire observed period (19:46-20:16) shows continuous "no active browser" state.

3. [P2 -- CONFIRMED] WhatsApp session has 2 cookies (insufficient). Even when browser was previously active, QR scan detection fired on canvas-disappear heuristic before session fully persisted. WhatsApp Web needs 10+ cookies to load chat list. `diagnose_whatsapp_status` confirms: "Low cookie count: 2 (ideal: 10+); Chat-list not visible".

### C. Evidence

| Item | Status |
|------|--------|
| WhatsApp MCP server running | OK |
| Gmail credentials configured | OK |
| Poll-Gmail makes API calls | FAIL -- confirmed stub at watcher.ps1:210 |
| WhatsApp browser initialized | FAIL -- _browser=None entire window |
| WhatsApp chat list loaded | FAIL -- chat_list:False, cookies:2 |
| watcher.ps1 running on Feb 22 | UNKNOWN -- no POLL entries in log |

### D. Actionable Fixes

P1: Implement Gmail polling body in watcher.ps1 (replace READY_NO_MCP_CALL with claude --tool gmail_list_unread call). Infrastructure already built.
P1: Set AUTO_INIT_BROWSER=true in .env so browser launches on MCP server start.
P1: force_session_reset() + full QR rescan to get 10+ cookies.
P2: Mirror Gmail fix in watcher.sh; verify Gmail OAuth scopes; confirm watcher.ps1 running.
P3: Add initialize_browser() to _keyword_polling_loop startup; improve log levels.

### E. Verification Steps

Gmail: After fix, `tail -f Logs/actions.log | grep "POLL.*Gmail"` should show `POLL|Gmail|COMPLETE|detected:N`.
WhatsApp: After AUTO_INIT_BROWSER=true, `grep AUTO_INIT Logs/actions.log` → `AUTO_INIT_OK`. After QR rescan, `verify_session_saved()` → `cookies_whatsapp >= 10`.

## Outcome

- ✅ Impact: Identified two confirmed P1 blockers: Gmail polling is a code stub (never calls API), WhatsApp browser never auto-initializes. Both issues are actionable and fixable without major refactoring.
- 🧪 Tests: Read-only analysis -- no code modified
- 📁 Files: Logs/actions.log, Logs/whatsapp_debug.log, .claude/watcher.ps1, .claude/whatsapp_fastmcp.py (analyzed)
- 🔁 Next prompts: Implement Gmail polling body in watcher.ps1; add AUTO_INIT_BROWSER=true to .env; run force_session_reset and full QR rescan
- 🧠 Reflection: The key insight is that the infrastructure is all there (Process-GmailMessage, state dedup, skill invocation) -- only the Gmail API trigger is missing. Similarly, WhatsApp polling loop runs but always skips. Both are one-line/one-config fixes away from working.

## Evaluation notes (flywheel)

- Failure modes observed: None -- log evidence was unambiguous once the right grep patterns were used
- Graders run and results (PASS/FAIL): Read-only analysis -- N/A
- Prompt variant (if applicable): null
- Next experiment (smallest change to try): Add `AUTO_INIT_BROWSER=true` to .env and restart MCP server; observe whether keyword polls start executing (rather than skipping)
