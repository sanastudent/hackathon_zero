---
id: 001
title: Watcher auto-process email handler
stage: green
date: 2026-02-22
surface: agent
model: claude-sonnet-4-6
feature: fix-watcher-auto-process
branch: 002-silver-tier
user: User
command: /sp.implement --feature "fix-watcher-auto-process"
labels: ["watcher","gmail","auto-process","email","retry","skill"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/watcher.ps1
  - .claude/watcher.sh
tests:
  - Manual: drop email_*.md into Needs_Action/ and verify gmail_email_handler is invoked automatically
  - Manual: verify retry fires after 10s on failure
  - Manual: verify ESCALATE log entry appears after both attempts exhausted
---

## Prompt

--feature "fix-watcher-auto-process"
Problem: Gmail watcher detects email but doesn't auto process them. Manual skills call works.
Fix: Update watcher.ps1 Poll-Gmail function to:
- After creating email_*.md, automatically call gmail_email_handler skill
- Add retry if skill fails, Add logging: "Auto-processing email via gmail_email_handler"
  Ensure skill creates draft and approval request

## Response snapshot

Added `Invoke-GmailEmailHandler` (PS) and `invoke_gmail_email_handler` (Bash) functions to both
watcher scripts. Each function:
- Logs "Auto-processing email via gmail_email_handler: <filename>"
- Calls `claude -p "Use the gmail_email_handler skill to process Needs_Action/<filename>"`
- Retries once after 10s on failure
- Logs PROCESS SUCCESS/FAIL per attempt, ESCALATE after all retries exhausted

Updated three call sites:
1. `Process-GmailMessage` / `process_gmail_message` — after file creation + state recording
2. Filesystem watcher email detection block — replaces manual notification with auto-call
3. State file is written BEFORE skill invocation to prevent re-processing on restart

## Outcome

- Impact: email_*.md files created by Gmail watcher or dropped manually are now auto-processed
  by gmail_email_handler skill without human copy-paste of prompt
- Tests: syntax validated (PS parser + bash -n); functional test requires live watcher run
- Files: .claude/watcher.ps1, .claude/watcher.sh
- Next prompts: test end-to-end with a real Gmail credential and email; verify draft appears in Pending_Approval/
- Reflection: State-before-skill ordering prevents double-processing on watcher restart

## Evaluation notes (flywheel)

- Failure modes observed: none (syntax clean)
- Graders run and results (PASS/FAIL): PS syntax parser PASS, bash -n PASS
- Prompt variant (if applicable): none
- Next experiment: add --dangerously-skip-permissions flag to claude -p call if needed for non-interactive mode
