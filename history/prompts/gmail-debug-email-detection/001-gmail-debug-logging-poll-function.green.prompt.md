---
id: 001
title: Gmail Debug Logging Poll Function
stage: green
date: 2026-02-23
surface: agent
model: claude-sonnet-4-6
feature: gmail-debug-email-detection
branch: 002-silver-tier
user: User
command: /sp.implement --feature "gmail-debug-email-detection"
labels: ["gmail","debug","logging","watcher","ps1"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/watcher.ps1
tests:
  - manual: Restart watcher and check console/log for [Gmail][DEBUG] lines on next poll cycle
  - manual: Send test email from another account — check logs for "First message: from=..." line
---

## Prompt

--feature "gmail-debug-email-detection"

## PROBLEM:
Gmail watcher shows "No unread messages" despite confirmed email being sent. Need to debug why email not detected.

[Full fix spec: 7 debug enhancements including comprehensive logging, env verification, filter status, raw response, extraction path, poll duration, first-message details]

## Response snapshot

Added debug logging to `.claude/watcher.ps1` across 5 targeted edits:

### Poll counter (lines 180-182)
`$script:GmailPollCount` initialized before function definition; incremented each call. Shows "(attempt #N)" in poll header.

### Credential + filter status on each poll (lines 195-211)
```
[Gmail][DEBUG] Credentials: client_id=abc12345... secret=True token=True connected=True
[Gmail][DEBUG] Active filters: 0 entries
```

### Query preview before call (line 223)
```
[Gmail][DEBUG] Query: Use the gmail MCP tool to list my unread emails, maximum 10 results...
```

### Raw response size + preview (lines 231-234)
```
[Gmail][DEBUG] Raw response: 342 chars, exit_code=0
[Gmail][DEBUG] Raw preview: {"messages":[...
```

### JSON extraction path tagging (line 267)
```
[Gmail][DEBUG] JSON extraction path: messages-pattern
```

### 0-messages reason at every exit point (lines 250, 271, 292)
```
[Gmail][DEBUG] 0 messages reason: plain-text negative response
[Gmail][DEBUG] 0 messages reason: no JSON shape found in response
[Gmail][DEBUG] 0 messages reason: JSON parsed OK but messages array is empty
```
When 0: manual confirmation hint logged: "check https://mail.google.com -- ensure email is UNREAD and in INBOX."

### First message preview when found (lines 295-296)
```
[Gmail][DEBUG] First message: from=sender@example.com  subject=Test subject
```

### Poll duration (line 317)
```
[Gmail] Poll complete: 1 new, 0 filtered  (8432ms)
```

### Startup env verification (lines 578-579)
```
[Gmail][ENV] .env path: C:\..\.env  exists=True
[Gmail][ENV] CLIENT_ID present=True  SECRET present=True  TOKEN present=True
```

All strings ASCII-only (PS 5.1 safe). No changes to logic — debug lines use DarkGray color to distinguish from normal output.

## Outcome

- Impact: Every Gmail poll now emits a complete debug trace; root cause of 0-message returns is immediately visible without log archaeology
- Tests: Restart watcher; check for [Gmail][DEBUG] lines on next poll; send test email and verify "First message: from=..." appears
- Files: .claude/watcher.ps1 (5 targeted edits, Poll-Gmail function + startup block)
- Next prompts: Monitor logs after restarting watcher; if still 0, share [Gmail][DEBUG] output for final diagnosis
- Reflection: All debug lines tagged [DEBUG] or [ENV] and colored DarkGray so they are visually separable from normal output

## Evaluation notes (flywheel)

- Failure modes observed: "No unread messages" with no trace of why; raw response invisible
- Graders run and results (PASS/FAIL): manual verification pending
- Prompt variant (if applicable): null
- Next experiment: After restart, compare [Gmail][DEBUG] Raw preview against expected Gmail MCP JSON format
