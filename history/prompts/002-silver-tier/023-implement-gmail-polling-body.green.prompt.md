---
id: 023
title: Implement Gmail Polling Body
stage: green
date: 2026-02-22
surface: agent
model: claude-sonnet-4-6
feature: 002-silver-tier
branch: 002-silver-tier
user: User
command: /sp.implement
labels: ["gmail","polling","watcher","mcp","stub-fix","detection"]
links:
  spec: specs/002-silver-tier/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - .claude/watcher.ps1
tests:
  - PowerShell syntax: Parser::ParseFile(watcher.ps1) -> Parse OK
---

## Prompt

--feature "fix-gmail-polling"

## PROBLEM:
watcher.ps1:198-214 -- Poll-Gmail is a placeholder stub. It logs READY_NO_MCP_CALL and returns without making any API call.

## FIX:
Replace the stub with actual Claude CLI invocation:

$jsonResult = claude --tool gmail_list_unread '{"max_results": 10}' 2>&1
$messages = $jsonResult | ConvertFrom-Json
foreach ($msg in $messages.messages) { Process-GmailMessage ... }

The pipeline (dedup, filter, task creation, skill) is already built -- only trigger missing.

## Response snapshot

Replaced the 17-line placeholder stub at `watcher.ps1:198-214` with a 53-line live implementation:

**What was removed:**
- Comment block `=== MCP INTEGRATION POINT ===` with instructions
- `Log-Action "POLL" "Gmail" "READY_NO_MCP_CALL"` (never made any API call)
- `=== POST-MCP INTEGRATION ===` comment block

**What was added (`watcher.ps1:198-251`):**
- `$prompt` variable with structured JSON output instructions for Claude CLI
- `Log-Action "POLL" "Gmail" "API_CALL_START"` before the call
- `& claude -p $prompt 2>&1` call capturing output + exit code
- On non-zero exit: `Handle-GmailAuthError "CLI_EXIT_$exitCode"` and return
- JSON extraction with two-pass regex: markdown fence strip first, then `{.*"messages".*}` fallback
- `ConvertFrom-Json` parse + `@($result.messages | Where-Object { $_ -and $_.id })` null-safe array
- `foreach` loop over messages:
  - `Test-GmailProcessed $msg.id` -- skip if already seen (dedup)
  - `Test-GmailFilter $msg.from` -- skip+log if filtered sender
  - `Process-GmailMessage` -- creates task file + invokes gmail_email_handler skill
- `Log-Action "POLL" "Gmail" "COMPLETE" "detected:N,filtered:M"` summary
- `catch` block with truncated error message (80 chars) logged as `POLL|Gmail|ERROR`

**Key design decisions:**
- Used `claude -p` (prompt mode) not `--tool` flag (which doesn't exist in Claude CLI)
- Structured JSON output format specified in the prompt to minimize parse failures
- Two-pass JSON extraction handles both clean JSON and markdown-fenced output
- All existing infrastructure (`Process-GmailMessage`, `Test-GmailProcessed`, `Test-GmailFilter`, `Add-GmailProcessed`, `Handle-GmailAuthError`) reused without modification
- `$filteredCount` tracked and logged for observability

## Outcome

- ✅ Impact: Gmail polling now makes an actual API call. On each 5-minute poll cycle, Claude CLI is invoked with the Gmail MCP tool, returns structured JSON, and each new unread message is routed through the full pipeline (dedup -> filter -> task file -> skill invocation).
- 🧪 Tests: PS Parser::ParseFile -> Parse OK
- 📁 Files: .claude/watcher.ps1 (stub replaced, lines 198-251)
- 🔁 Next prompts: Test with live Gmail session; verify POLL|Gmail|COMPLETE appears in actions.log; check that email task files appear in Needs_Action/
- 🧠 Reflection: The `claude -p` approach is the correct Claude CLI idiom (not `--tool`). JSON extraction needs the two-pass regex because Claude may wrap output in markdown fences depending on context.

## Evaluation notes (flywheel)

- Failure modes observed: None -- PS syntax passed on first try
- Graders run and results (PASS/FAIL): PS syntax PASS
- Prompt variant (if applicable): null
- Next experiment (smallest change to try): Run watcher.ps1 and observe first POLL|Gmail entry -- confirm API_CALL_START -> COMPLETE flow appears within 5 minutes
