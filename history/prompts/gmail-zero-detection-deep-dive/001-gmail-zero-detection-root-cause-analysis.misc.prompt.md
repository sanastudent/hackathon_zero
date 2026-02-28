---
id: 001
title: Gmail Zero Detection Root Cause Analysis
stage: misc
date: 2026-02-23
surface: agent
model: claude-sonnet-4-6
feature: gmail-zero-detection-deep-dive
branch: 002-silver-tier
user: User
command: /sp.analyze --scope "gmail-zero-detection-deep-dive"
labels: ["gmail","mcp","analysis","root-cause","watcher","config"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .mcp.json
  - .claude/mcp_config.json
  - .claude/watcher.ps1
  - .claude/gmail_filters.txt
  - Logs/gmail_test_raw.txt
  - Logs/actions.log
tests:
  - manual: Re-run .claude/test_gmail_api.ps1 after fix — expect status SUCCESS or EMPTY_INBOX
---

## Prompt

--scope "gmail-zero-detection-deep-dive"

## PROBLEM:
Gmail watcher consistently returns 0 messages despite confirmed emails in account. Test script shows API works but returns 0.

[Full investigation scope as provided in command args — query analysis, email metadata, MCP config, watcher vs manual discrepancy, credential scope verification]

## Response snapshot

Read-only analysis of watcher.ps1, .mcp.json, .claude/mcp_config.json, gmail_filters.txt, Logs/gmail_test_raw.txt, Logs/actions.log.

### CONFIRMED ROOT CAUSE:
`Logs/gmail_test_raw.txt` contains:
  {"error": "No Gmail MCP tool is available in this session. Only WhatsApp MCP tools are currently configured."}

`.mcp.json` only has `whatsapp` server — no `gmail` entry. Claude CLI has no Gmail tool.

### Secondary issues:
- C3: `@anthropic/gmail-mcp-server` is not a real npm package
- C4: watcher silently swallows {"error":...} responses as 0-message results
- C5: Zero API_CALL_START log entries despite credentials being set in .env

### Fixes identified:
1. Add gmail block to .mcp.json (merge from .claude/mcp_config.json)
2. Fix npm package name to @gongrzhe/server-gmail or equivalent
3. Add $result.error guard in watcher.ps1 after ConvertFrom-Json
4. Verify poll loop is firing after watcher start

## Outcome

- Impact: Identified complete root cause chain for Gmail zero-detection; no code changes (read-only analysis)
- Tests: Re-run .claude/test_gmail_api.ps1 after implementing fixes
- Files: Read-only — no files modified
- Next prompts: /sp.implement fix for .mcp.json gmail entry and watcher error guard
- Reflection: The key evidence was Logs/gmail_test_raw.txt showing Claude's explicit error message about missing Gmail MCP tool; all other symptoms were downstream of this single config gap

## Evaluation notes (flywheel)

- Failure modes observed: Silent error swallow in watcher masked root cause; .claude/mcp_config.json created false confidence that Gmail was configured
- Graders run and results (PASS/FAIL): not applicable (analysis only)
- Prompt variant (if applicable): null
- Next experiment: After fix, monitor actions.log for API_CALL_START entries to confirm polling works end-to-end
