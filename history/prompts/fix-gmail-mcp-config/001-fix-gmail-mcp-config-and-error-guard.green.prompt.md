---
id: 001
title: Fix Gmail MCP Config and Error Guard
stage: green
date: 2026-02-23
surface: agent
model: claude-sonnet-4-6
feature: fix-gmail-mcp-config
branch: 002-silver-tier
user: User
command: /sp.implement --feature "fix-gmail-mcp-config"
labels: ["gmail","mcp","config","watcher","bugfix"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .mcp.json
  - .claude/watcher.ps1
tests:
  - manual: Run .claude/test_gmail_api.ps1 — expect status SUCCESS or EMPTY_INBOX (not NO_JSON or CLI_ERROR)
  - manual: Restart watcher and check actions.log for API_CALL_START entries
---

## Prompt

--feature "fix-gmail-mcp-config"

## PROBLEM:
Gmail MCP server missing from .mcp.json -- Claude CLI can't see it. Error response treated as 0 messages.

## FIXES:
1. Update .mcp.json -- add Gmail MCP server using correct package @gongrzhe/server-gmail
2. Update watcher.ps1 -- add error guard for $result.error
3. Test with .claude/test_gmail_api.ps1 after fixes

## Response snapshot

### Fix 1: .mcp.json
Added `gmail` MCP server block before `whatsapp`:
```json
"gmail": {
  "command": "npx",
  "args": ["-y", "@gongrzhe/server-gmail"],
  "env": {
    "GMAIL_CLIENT_ID": "${GMAIL_CLIENT_ID}",
    "GMAIL_CLIENT_SECRET": "${GMAIL_CLIENT_SECRET}",
    "GMAIL_REFRESH_TOKEN": "${GMAIL_REFRESH_TOKEN}"
  }
}
```
Claude CLI will now have the gmail tool available when invoked.

### Fix 2: watcher.ps1 (lines 245-251)
Added error guard immediately after ConvertFrom-Json:
```powershell
if ($result.error) {
    $errMsg = [string]$result.error
    Write-Host "[Gmail] MCP error: $errMsg" -ForegroundColor Red
    Log-Action "POLL" "Gmail" "MCP_ERROR" "err:..."
    return
}
```
Previously, {"error":"..."} was parsed as a 0-message result silently. Now it logs visibly and exits cleanly.

## Outcome

- Impact: Gmail MCP now registered in .mcp.json; Claude CLI will have the gmail tool on next invocation; MCP errors surface as [Gmail] MCP error: ... instead of silent 0-count
- Tests: Run .claude/test_gmail_api.ps1 to verify; expect status change from NO_JSON to SUCCESS or EMPTY_INBOX
- Files: .mcp.json (gmail block added), .claude/watcher.ps1 (error guard at line 245-251)
- Next prompts: Re-run test_gmail_api.ps1; if still 0 emails, check Gmail API scope (readonly vs modify); if errors, verify npx can resolve @gongrzhe/server-gmail
- Reflection: Root fix was a single JSON block addition; error guard prevents future silent failures from masking MCP issues

## Evaluation notes (flywheel)

- Failure modes observed: Missing MCP registration; silent error swallow
- Graders run and results (PASS/FAIL): manual test pending
- Prompt variant (if applicable): null
- Next experiment: Run test_gmail_api.ps1 and compare status code before/after fix
