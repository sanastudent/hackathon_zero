---
id: 001
title: Python Gmail Watcher Standalone
stage: green
date: 2026-02-24
surface: agent
model: claude-sonnet-4-6
feature: replace-gmail-watcher-code
branch: 002-silver-tier
user: User
command: /sp.implement --feature "replace-gmail-watcher-code"
labels: ["gmail","watcher","python","refactor","standalone"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/gmail_watcher.py (created, 17,525 bytes)
  - .claude/gmail_watcher.ps1 (kept as backup)
  - Dashboard.md (updated)
tests:
  - python -m py_compile .claude/gmail_watcher.py → SYNTAX OK
---

## Prompt

--feature "replace-gmail-watcher-code"

## TASK:
Replace the content of `.claude/gmail_watcher.ps1` with new improved Gmail watcher Python code.
[...full prompt with Python class code referencing watchers.base_watcher, utils.auth_helper, etc.]

## Response snapshot

Dependency check revealed the provided Python code imports from modules that don't exist in this project:
- watchers.base_watcher.BaseWatcher
- utils.auth_helper.OAuth2Helper / load_auth_from_env
- utils.dedupe_state.DedupeTracker
- utils.frontmatter_utils.save_action_item
- models.action_item.ActionItemSchema, determine_risk_level, determine_priority

User selected: "Adapt the code" — rewrite as fully standalone using existing project patterns.

Adaptation approach (based on gmail_fastmcp.py patterns):
- Credentials: GMAIL_CLIENT_ID / GMAIL_CLIENT_SECRET / GMAIL_REFRESH_TOKEN from .env
- DedupeTracker: inline JSON-based class (.claude/.gmail_dedupe.json)
- determine_risk_level / determine_priority: inline keyword matching
- Logging: stderr + Logs/actions.log (same as fastmcp)
- GmailWatcher class preserved with identical public API
- run() polling loop reads interval from schedule_config.txt

Files created/updated:
- .claude/gmail_watcher.py (17,525 bytes) — passes py_compile syntax check
- .claude/gmail_watcher.ps1 — kept as backup (not deleted)
- Dashboard.md — updated standalone reference to include .py

## Outcome

- ✅ Impact: Standalone Python Gmail watcher created; no missing module dependencies
- 🧪 Tests: python -m py_compile → SYNTAX OK
- 📁 Files: .claude/gmail_watcher.py created; Dashboard.md updated; PS1 backup retained
- 🔁 Next prompts: Delete .claude/gmail_watcher.ps1 when confident Python version is stable
- 🧠 Reflection: Original code from a different architecture (class hierarchy with BaseWatcher). Adapted to flat standalone pattern matching gmail_fastmcp.py. Kept GmailWatcher class structure intact but inlined all dependencies.

## Evaluation notes (flywheel)

- Failure modes observed: Import-time crash would have occurred if code was written as-is
- Graders run and results (PASS/FAIL): py_compile PASS
- Prompt variant (if applicable): Adapted (not verbatim)
- Next experiment (smallest change to try): Run the watcher with live credentials to confirm end-to-end
