---
id: "001"
title: Gmail Watcher Standalone Scripts and Skill
stage: green
date: 2026-02-21
surface: agent
model: claude-sonnet-4-6
feature: gmail-watcher
branch: 002-silver-tier
user: User
command: /sp.implement
labels: ["gmail","watcher","skill","silver-tier","implementation"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/gmail_watcher.ps1
  - .claude/gmail_watcher.sh
  - .claude/skills/gmail_email_handler.md
  - Dashboard.md
tests:
  - Manual: email_*.md created in Needs_Action/ → gmail_email_handler drafts reply → approval_processor submits → email_sender sends via Gmail MCP
---

## Prompt

--feature 'gmail-watcher'                                                                                                        Add Gmail watcher to Silver Tier:                                                                                                         Update .claude/mcp_config.json with Gmail MCP server, Create .claude/gmail_watcher.ps1 and .sh(poll every 5min, create email_*.md in Needs_Action/)                                                                                                           Create .claude/skills/gmail_email_handler.md (process email -> draft reply) , Update watcher.ps1/.sh to inclaude Gmail as third watcher , Update Dashboard.md with Gmail status , Add Gmail placeholder to .env.example , Test: email -> Needs_Action/ -> draft -> approval -> send

## Response snapshot

Implemented the gmail-watcher feature additions for Silver Tier. Pre-flight check showed:
- mcp_config.json: Gmail already configured ✅
- .env.example: Gmail placeholders already present ✅
- watcher.ps1/sh: Gmail already integrated as Watcher 2 ✅
- Dashboard.md: Gmail status already present ✅

Created the three missing artifacts:
1. `.claude/gmail_watcher.ps1` — Standalone PowerShell Gmail poller (5min interval, filter matching, duplicate detection, auth error handling, MCP integration point documented)
2. `.claude/gmail_watcher.sh` — Standalone Bash Gmail poller (identical behavior, POSIX-compatible)
3. `.claude/skills/gmail_email_handler.md` — Silver-tier email processing skill (triage, draft reply, auto-submit to approval_processor, full pipeline: email_*.md → Plans/ draft → Pending_Approval/ → email_sender → Done/)

Updated Dashboard.md: skill count 9→10, added gmail_watcher script references, added History entry, updated timestamps.

## Outcome

- ✅ Impact: Three missing Gmail watcher artifacts created. Full email pipeline now documented end-to-end in a dedicated skill. Standalone scripts allow Gmail polling to run independently of the multi-watcher.
- 🧪 Tests: Manual acceptance test defined — email arrives in Gmail → watcher creates email_*.md → gmail_email_handler drafts reply → approval_processor submits → email_sender sends → Done/
- 📁 Files: .claude/gmail_watcher.ps1, .claude/gmail_watcher.sh, .claude/skills/gmail_email_handler.md, Dashboard.md
- 🔁 Next prompts: Configure Gmail OAuth credentials in .env to activate MCP integration; test full pipeline with a real email
- 🧠 Reflection: Many Silver Tier tasks were already marked complete and implemented. The user's request targeted specific gaps (standalone scripts + gmail_email_handler skill) that were not covered by existing tasks.

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results (PASS/FAIL): n/a (manual acceptance testing)
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): Activate Gmail MCP by adding OAuth credentials to .env and testing the poll_gmail() function with a real mailbox
