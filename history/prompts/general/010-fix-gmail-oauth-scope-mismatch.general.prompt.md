---
id: 010
title: Fix Gmail OAuth Scope Mismatch
stage: general
date: 2026-02-24
surface: agent
model: claude-sonnet-4-6
feature: fix-gmail-scope-mismatch
branch: 002-silver-tier
user: User
command: /sp.implement
labels: ["gmail","oauth","fix","invalid_scope","scope"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/gmail_watcher.py
  - .claude/gmail_fastmcp.py
tests:
  - .claude/test_gmail_minimal.py (all 3 scope variants — PASS on fix scope)
---

## Prompt

--feature "fix-gmail-scope-mismatch"

## PROBLEM:
Gmail watcher failing with "invalid_scope" because token was authorized with "https://mail.google.com/" but code requests granular scopes.

## FIX:
In both .claude/gmail_watcher.py (line 168) and .claude/gmail_fastmcp.py (line 191), change the scopes list from:
    scopes=["https://www.googleapis.com/auth/gmail.modify", "https://www.googleapis.com/auth/gmail.readonly"]
TO:
    scopes=["https://mail.google.com/"]

## VERIFICATION:
After fix, run:
    python .claude/test_gmail_minimal.py
Expected: SUCCESS with "✅ Works with scope: https://mail.google.com/"

## Response snapshot

**Fix applied to both files**:
- `.claude/gmail_watcher.py` `_get_credentials()`: replaced 2-scope list with `["https://mail.google.com/"]`
- `.claude/gmail_fastmcp.py` `_get_credentials()`: replaced 3-scope list with `["https://mail.google.com/"]`

**Test results** (`python .claude/test_gmail_minimal.py`):
- Test 1 (old `gmail.modify` + `gmail.readonly`): `invalid_scope` — confirmed root cause
- Test 2 (old `gmail.modify` + `gmail.readonly` + `gmail.send`): `invalid_scope` — confirmed root cause
- Test 3 (`https://mail.google.com/`): Token refresh SUCCESS, API call SUCCESS, ~201 unread messages

## Outcome

- ✅ Impact: Gmail watcher and MCP server can now authenticate and poll inbox successfully
- 🧪 Tests: test_gmail_minimal.py — all 3 variants tested; fix scope passes, old scopes fail (confirming root cause)
- 📁 Files: gmail_watcher.py and gmail_fastmcp.py scopes updated (2-line fix across 2 files)
- 🔁 Next prompts: Start gmail_watcher.py and verify emails appear in Needs_Action/; restart MCP server
- 🧠 Reflection: Scope strings for Google OAuth must match EXACTLY what the token was originally authorized with; granular scopes and the legacy full-access scope are not interchangeable

## Evaluation notes (flywheel)

- Failure modes observed: None — minimal targeted fix, test script confirmed before and after
- Graders run and results (PASS/FAIL): test_gmail_minimal.py — PASS on fix scope, FAIL on old scopes (expected)
- Prompt variant (if applicable): sp.implement with targeted fix description
- Next experiment: Monitor Logs/actions.log after watcher restart to confirm POLL entries appear without errors
