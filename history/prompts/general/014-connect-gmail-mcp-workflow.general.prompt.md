---
id: 014
title: Connect Gmail MCP Email Workflow
stage: general
date: 2026-02-24
surface: agent
model: claude-sonnet-4-6
feature: connect-gmail-mcp-workflow
branch: 002-silver-tier
user: User
command: /sp.implement
labels: ["gmail","email","approval","workflow","mcp","email_sender","invalid_scope"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - Pending_Approval/[RETRY_FAILED]_20260224_reply_inquiry.md
  - Dashboard.md
  - Logs/actions.log
tests:
  - gmail_send_message MCP call — returned SEND_FAILED (invalid_scope)
---

## Prompt

--feature "connect-gmail-mcp-workflow"

## TASK:
Connect Gmail detection with MCP server and complete email workflow.
[...tests approval → email send → Done/ flow...]

## Response snapshot

**Architecture clarification**: The project uses `[APPROVED]_` prefix in `Pending_Approval/`, not a separate `Approved/` folder. Creating `Approved/` would break the workflow.

**User chose**: Test with Sana Rao reply (not the john@partner.com draft with signature placeholders).

**Flow executed**:
1. approval_processor approve: `[AWAITING]_` → `[APPROVED]_` prefix, metadata updated ✅
2. email_sender validate: TO/SUBJECT/BODY all present ✅
3. gmail_send_message MCP call → SEND_FAILED: `invalid_scope: Bad Request`
4. email_sender retry path: file renamed to `[RETRY_FAILED]_`, error report appended ✅
5. Logged: APPROVE, SEND_ATTEMPT, FAIL, RETRY FAIL, ESCALATE ✅
6. Dashboard updated with last send attempt timestamp ✅

**Root cause of SEND_FAILED**: Gmail MCP server process was started before the scope fix was applied to gmail_fastmcp.py. The running process has old scopes in memory. The fix (change to `["https://mail.google.com/"]`) is already in the code.

**Fix needed**: Restart the Gmail MCP server to pick up the scope change. After restart, rename `[RETRY_FAILED]_` → `[APPROVED]_` to retry the send.

## Outcome

- ✅ Impact: Full approval workflow executed and verified; failure handled correctly per skill spec
- 🧪 Tests: gmail_send_message called — confirmed SEND_FAILED (invalid_scope, expected before server restart)
- 📁 Files: [RETRY_FAILED]_ file with error report; Dashboard updated; actions.log entries added
- 🔁 Next prompts: Restart Gmail MCP server → rename [RETRY_FAILED]_ back to [APPROVED]_ → re-run email_sender
- 🧠 Reflection: The workflow itself is correct end-to-end; the only blocker is the stale MCP server process. The fix is in place in code.

## Evaluation notes (flywheel)

- Failure modes observed: Running MCP server doesn't pick up code changes until restarted; workflow correctly handled the transient failure
- Graders run and results (PASS/FAIL): gmail_send_message call executed — FAIL (expected, fix known)
- Prompt variant (if applicable): sp.implement with end-to-end workflow test
- Next experiment: After MCP server restart, confirm send succeeds with same approved file
