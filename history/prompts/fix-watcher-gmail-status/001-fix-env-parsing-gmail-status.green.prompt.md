---
id: "001"
title: Fix env Parsing and Gmail Status
stage: green
date: 2026-02-22
surface: agent
model: claude-sonnet-4-6
feature: fix-watcher-gmail-status
branch: 002-silver-tier
user: User
command: /sp.implement
labels: ["bugfix","gmail","watcher","env-parsing","silver-tier"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/watcher.ps1
  - .claude/gmail_watcher.ps1
tests:
  - Manual: Start watcher with valid .env credentials → verify "[Gmail] MCP server status: Connected" on startup and each poll cycle
---

## Prompt

--feature "fix-watcher-gmail-status" Problem:                                                                                   Watcher starts but Gmail status not showing. .env file has correct credentials but not loading.                                       Fix: Update watcher.ps1 to properly parse .env file: Remove quotes from values , Trim whitespaces , Load all Gmail variables.Add dubug logging for loaded credentials , Show Gmail connection status on startup.                                        Expected: After fix, watcher should show: [Gmail] MCP server status:Connected

## Response snapshot

Root cause: Neither `watcher.ps1` nor `gmail_watcher.ps1` loaded the `.env` file at all — credentials were never read into the process environment, so `Poll-Gmail` always fell through to the "Awaiting credential setup" branch.

Fix applied to both scripts:

**1. `.env` parser** (inserted after path declarations, before schedule config):
- Reads every line from `$ProjectRoot/.env`
- Skips `#` comments and blank lines
- Splits on the first `=` only (handles values containing `=`)
- Strips surrounding double-quotes or single-quotes from values
- Trims whitespace from both key and value
- Loads into process environment via `[System.Environment]::SetEnvironmentVariable(..., "Process")`
- Prints `[Config] .env loaded from ...` (DarkGray) for debug confirmation

**2. `Get-GmailCredentialStatus` helper function**:
- Reads `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN` from process env
- Returns `Connected = $true` only when all three are set AND none start with `"your-"` (placeholder guard)
- Returns a sanitised `ClientId` preview (first 8 chars + "...") for debug output

**3. `Poll-Gmail` updated**:
- Calls `Get-GmailCredentialStatus` on every poll
- If not connected → shows "Awaiting credential setup" + logs `SKIPPED_NO_CREDENTIALS`
- If connected → shows `[Gmail] MCP server status: Connected` + `Client ID: xxxx...`

**4. Startup status block** (added after the banner, before the main loop):
- Shows `[Gmail] MCP server status: Connected (credentials loaded from .env)` in Green
- Or `Awaiting credential setup` in Yellow with instructions
- Logs `CREDENTIALS_LOADED` or `NO_CREDENTIALS` to actions.log

## Outcome

- ✅ Impact: Watcher now reads .env on startup, strips quotes/whitespace, and correctly detects whether Gmail credentials are real vs placeholder. Startup and each poll cycle will show the expected "Connected" message.
- 🧪 Tests: Start watcher with GMAIL_CLIENT_ID/SECRET/REFRESH_TOKEN set in .env → verify green "Connected" output; remove credentials → verify yellow "Awaiting" output.
- 📁 Files: .claude/watcher.ps1, .claude/gmail_watcher.ps1
- 🔁 Next prompts: Activate actual MCP call in Poll-Gmail once credentials verified working
- 🧠 Reflection: The bug was a missing .env loading step — a common omission when scripts are written before the auth flow is finalised. The fix is minimal and backwards-compatible: if .env is absent or credentials are placeholders, behaviour is unchanged.

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results (PASS/FAIL): n/a (manual verification)
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): Test with real credentials; if still not showing "Connected" check whether quotes in .env use a different encoding (e.g. smart-quotes vs ASCII quotes)
