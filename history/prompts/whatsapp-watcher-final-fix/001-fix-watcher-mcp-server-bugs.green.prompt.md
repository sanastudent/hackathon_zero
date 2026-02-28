---
id: 001
title: Fix watcher and MCP server bugs
stage: green
date: 2026-02-16
surface: agent
model: claude-opus-4-6
feature: whatsapp-watcher-final-fix
branch: 002-silver-tier
user: architect
command: /sp.implement
labels: ["bugfix","watcher","whatsapp","mcp"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/watcher.ps1
  - .claude/whatsapp_fastmcp.py
  - .claude/test_whatsapp_final.ps1
  - .claude/README_WATCHER.md
tests:
  - .claude/test_whatsapp_final.ps1 (12/12 pass)
---

## Prompt

Fix remaining issues in WhatsApp watcher and MCP server:

1. Fix watcher.ps1 date formatting error (line 309):
   - Current: Write-Host "Multi-watcher started at $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
   - Problem: Unicode character issue in PowerShell
   - Fix: Use simple string concatenation without nested formatting
   - New: Write-Host ("Multi-watcher started at " + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))

2. Fix log file locking issue:
   - Add retry mechanism with timeout (3 attempts, 1 second delay)
   - Use try/catch with multiple write attempts
   - If all fail, write to console only and continue

3. Fix WhatsApp MCP server KeyboardInterrupt/CancelledError:
   - Add proper signal handling for Ctrl+C
   - Ensure clean shutdown without traceback
   - Add try/except around main loop
   - Log shutdown gracefully

4. Add proper error recovery in watcher:
   - If log write fails, continue monitoring
   - Log errors to console but don't crash
   - Add file lock detection and auto-retry

5. Create test script to verify all fixes:
   - .claude/test_whatsapp_final.ps1
   - Test server startup
   - Test watcher log writing
   - Test message detection

6. Update documentation with:
   - Common issues and fixes
   - Log file troubleshooting
   - Date format workarounds

## Response snapshot

All 6 fixes implemented successfully. watcher.ps1: date format uses string concatenation instead of $() interpolation, Log-Action has 3-retry mechanism with 1s delay and console fallback, main loop has per-watcher try/catch for filesystem/Gmail/WhatsApp sections. whatsapp_fastmcp.py: added SIGINT/SIGTERM signal handlers, KeyboardInterrupt and CancelledError catch blocks, finally cleanup block to close browser. Test script created with 12 verification tests, all passing. README_WATCHER.md updated with troubleshooting sections for date formatting, log locking, MCP shutdown, and test suite instructions.

## Outcome

- Impact: Fixed 3 bugs (date format, log locking, MCP shutdown) and added resilience (per-watcher error recovery)
- Tests: 12/12 pass in test_whatsapp_final.ps1
- Files: 4 files modified/created
- Next prompts: Test watcher in production, verify MCP server clean shutdown with real WhatsApp session
- Reflection: PowerShell Join-Path only accepts 2 path segments on Windows 10 — must nest calls for 3+ segments

## Evaluation notes (flywheel)

- Failure modes observed: PowerShell Join-Path with 3 args fails on Win10 (fixed in test script)
- Graders run and results (PASS/FAIL): All 12 tests PASS
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): Add integration test that actually starts/stops the MCP server process
