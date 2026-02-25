---
id: 001
title: Cookie Threshold 2 Debug Log
stage: green
date: 2026-02-19
surface: agent
model: claude-sonnet-4-6
feature: whatsapp-watcher-threshold
branch: 002-silver-tier
user: User
command: /sp.implement --feature "whatsapp-watcher-threshold"
labels: ["whatsapp","watcher","cookie-threshold","debug"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/watcher.ps1
tests:
  - PSParser::Tokenize(.claude/watcher.ps1) -- OK
---

## Prompt

Fix WhatsApp watcher session detection:

1. Change watcher.ps1 cookie threshold from 3 to 2
2. Add debug log: "WhatsApp session active with X cookies"
3. Ensure watcher polls even with 2 cookies

## Response snapshot

Single targeted edit to `Get-WhatsAppSessionStatus` in `.claude/watcher.ps1`:

- `$waCookies.Count -ge 3` → `$waCookies.Count -ge 2`
- Added `Write-Host "[WhatsApp] Debug: session active with X cookies"` (DarkGray) inside the valid branch
- Updated error message: "need >= 3" → "need >= 2"

The `Poll-WhatsApp` function already returns early when `$waStatus.Valid` is false,
so lowering the threshold to 2 automatically allows polling when 2 cookies are present.

Syntax: PSParser::Tokenize PASS

## Outcome

- Impact: Watcher now accepts 2-cookie sessions as valid (matches current session_state.json)
- Tests: syntax PASS
- Files: .claude/watcher.ps1 (3 lines changed in Get-WhatsAppSessionStatus)
- Next prompts: Restart watcher to see "session active with 2 cookies" debug log
- Reflection: Threshold was set to 3 initially for safety; 2 is sufficient for active Playwright session

## Evaluation notes (flywheel)

- Failure modes observed: session with 2 cookies rejected as invalid, watcher skipped WhatsApp polling
- Graders run and results (PASS/FAIL): syntax PASS
- Prompt variant (if applicable): null
- Next experiment: After QR scan completes fully, cookie count should rise to 15+; restore threshold to 3 then
