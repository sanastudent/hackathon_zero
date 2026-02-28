---
id: 001
title: Test Gmail API Direct Script
stage: green
date: 2026-02-23
surface: agent
model: claude-sonnet-4-6
feature: test-gmail-api-direct
branch: 002-silver-tier
user: User
command: /sp.implement --feature "test-gmail-api-direct"
labels: ["gmail","testing","diagnostic","claude-cli","mcp"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/test_gmail_api.ps1
tests:
  - manual: Run powershell -ExecutionPolicy Bypass -File .claude\test_gmail_api.ps1 and inspect Logs/gmail_api_test.log
---

## Prompt

--feature "test-gmail-api-direct"

## TASK:
Test Gmail API directly using Claude CLI to verify if unread emails are being detected.

## STEPS:

1. Create a test script `.claude/test_gmail_api.ps1` that:
   - Runs outside Claude session (using start-process)
   - Executes: `claude -p "Use the gmail MCP tool to list my unread emails. Return JSON with messages array containing id, from, subject"`
   - Captures output and saves to `Logs/gmail_test_result.json`

2. Log the result with:
   - Success/failure status
   - Number of messages found
   - First message details (if any)
   - Any error messages

3. Compare with watcher output:
   - If API finds emails but watcher doesn't -> watcher prompt issue
   - If API finds 0 emails -> Gmail API scope/credential issue
   - If API errors -> Gmail MCP server issue

## OUTPUT:
Create file `Logs/gmail_api_test.log` with results.

## Response snapshot

Created `.claude/test_gmail_api.ps1` with the following logic:

1. **Setup**: Resolves `$RepoRoot` from `$PSScriptRoot`, creates `Logs/` if missing, writes timestamped log to `Logs/gmail_api_test.log`.

2. **Claude CLI invocation**: Calls `claude -p <prompt>` with the same prompt format used by `Poll-Gmail` in watcher.ps1. Captures stdout+stderr via `2>&1`, records exit code and elapsed seconds. Raw output saved to `Logs/gmail_test_raw.txt`.

3. **Response classification** (mirroring the fixed watcher logic):
   - Plain-text negative ("No.", "There are no", etc.) → `EMPTY_INBOX`
   - Non-zero exit code → `CLI_ERROR`
   - No JSON shape found → `NO_JSON` (indicates MCP not configured)
   - Valid JSON, 0 messages → `SUCCESS` with 0 count
   - Valid JSON, N messages → `SUCCESS` with message details

4. **Watcher comparison advice**: Logged based on status — if watcher shows 0 but script found N, points to watcher prompt/extraction issue; if both show 0, inbox is consistent.

5. **Outputs**:
   - `Logs/gmail_api_test.log` — timestamped log with diagnosis
   - `Logs/gmail_test_raw.txt` — raw Claude CLI output
   - `Logs/gmail_test_result.json` — parsed JSON (if success)
   - `Logs/gmail_test_summary.json` — machine-readable summary

All strings ASCII-only (PS 5.1 safe).

## Outcome

- Impact: Provides a standalone diagnostic tool to isolate Gmail MCP / credential / watcher issues without running the full watcher loop
- Tests: Manual - run script, check log for RESULT lines and status field in summary JSON
- Files: .claude/test_gmail_api.ps1 (new)
- Next prompts: Run script and share Logs/gmail_api_test.log output for further diagnosis
- Reflection: Reused same JSON extraction and plain-text fallback patterns from the watcher fix for consistency

## Evaluation notes (flywheel)

- Failure modes observed: none (new file)
- Graders run and results (PASS/FAIL): not run
- Prompt variant (if applicable): null
- Next experiment: Run script against live Gmail MCP to confirm status classification
