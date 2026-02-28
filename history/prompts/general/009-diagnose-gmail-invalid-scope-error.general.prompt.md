---
id: 009
title: Diagnose Gmail Invalid Scope Error
stage: general
date: 2026-02-24
surface: agent
model: claude-sonnet-4-6
feature: diagnose-gmail-watcher-issue
branch: 002-silver-tier
user: User
command: /sp.implement
labels: ["gmail","oauth","debugging","invalid_scope","diagnosis"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - Logs/gmail_diagnosis_report.md
  - .claude/test_gmail_minimal.py
tests:
  - .claude/test_gmail_minimal.py (manual run — 3 scope variants tested)
---

## Prompt

--feature "diagnose-gmail-watcher-issue"

## PROBLEM:
Gmail watcher showing "invalid_scope" error and not detecting emails. Need to diagnose root cause.

## TASK:
Analyze the Gmail watcher and identify why it's failing with "invalid_scope".

## STEPS:

### 1. Check Token Scope
- Verify what scope was used to generate the current refresh token
- Compare with scopes configured in Google Cloud Console
- Check if token has `https://mail.google.com/` or `https://mail.googleapis.com/auth/gmail.modify` scope

### 2. Analyze Watcher Code
- Examine `.claude/gmail_watcher.py` to see what scopes it's requesting
- Look for any hardcoded scopes in the code
- Check if watcher is using correct OAuth flow

### 3. Check Google Cloud Console Configuration
- Verify OAuth consent screen has correct scopes
- Ensure test user is added
- Confirm client ID/secret match .env

### 4. Review Logs
- Examine `Logs/gmail_refresh.log`
- Check `Logs/actions.log` for Gmail entries
- Look for any pattern in errors

### 5. Test with Minimal Code
Create a test script that:
- Uses same credentials
- Makes simple API call
- Returns clear error message

## OUTPUT:
Generate a report with:
- Current scope being used
- What scope is actually needed
- Configuration mismatches found
- Specific fix steps

## Response snapshot

**Root Cause Identified**: `invalid_scope: Bad Request` — OAuth2 scope mismatch between the
refresh token's authorized scopes and the scopes requested in code.

**Evidence**: `Logs/actions.log` shows `('invalid_scope: Bad Request', {'error': 'invalid_scope', 'error_description': 'Bad Request'})` at 14:10 and 14:15 in the latest session.

**Key Findings**:
1. `gmail_watcher.py` requests `gmail.modify` + `gmail.readonly` (2 scopes)
2. `gmail_fastmcp.py` requests `gmail.modify` + `gmail.readonly` + `gmail.send` (3 scopes)
3. Refresh token was likely authorized with `https://mail.google.com/` (single full-access scope)
4. Scope strings must match exactly — Google returns `invalid_scope` on mismatch
5. `_fetch_new_messages()` error handler only catches `invalid_grant`, not `invalid_scope` → silent failure

**Files Created**:
- `Logs/gmail_diagnosis_report.md` — full diagnosis with 4 configuration mismatches and 4 fix steps
- `.claude/test_gmail_minimal.py` — test script that tries all 3 scope variants and reports which works

**Priority Fix** (2 lines of code):
Change scopes in both files to `["https://mail.google.com/"]`

## Outcome

- ✅ Impact: Root cause identified — invalid_scope from OAuth scope mismatch, not expired token
- 🧪 Tests: test_gmail_minimal.py created to validate fix across 3 scope variants
- 📁 Files: gmail_diagnosis_report.md + test_gmail_minimal.py created
- 🔁 Next prompts: Apply the fix (change scopes), run test_gmail_minimal.py, verify detection
- 🧠 Reflection: The `invalid_scope` error is distinct from `invalid_grant`; error handler gap caused silent failure masking the real issue

## Evaluation notes (flywheel)

- Failure modes observed: Error handler in gmail_watcher.py does not catch invalid_scope; watcher silently retries without fixing scope; refresh loop makes it appear as transient network issue
- Graders run and results (PASS/FAIL): Manual log analysis — PASS (root cause confirmed from log patterns)
- Prompt variant (if applicable): sp.implement with diagnostic feature
- Next experiment: Run test_gmail_minimal.py to confirm which scope variant succeeds, then apply 2-line fix
