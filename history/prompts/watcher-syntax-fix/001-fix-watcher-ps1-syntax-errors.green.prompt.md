---
id: 001
title: Fix watcher ps1 syntax errors
stage: green
date: 2026-02-16
surface: agent
model: claude-opus-4-6
feature: watcher-syntax-fix
branch: 002-silver-tier
user: architect
command: /sp.implement
labels: ["bugfix","watcher","powershell","syntax"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/watcher.ps1
  - .claude/test_whatsapp_final.ps1
tests:
  - .claude/test_whatsapp_final.ps1 (14/14 pass)
---

## Prompt

Fix remaining syntax errors in watcher.ps1:
1. Fix line 414: Expression in pipeline error
2. Fix lines 435 and 448: Array index expression error
3. Fix line 458: String terminator missing
4. Run full validation after fixes

## Response snapshot

Root cause identified: Unicode box-drawing characters (U+2550-U+2569) in the startup banner (lines 316-322) caused PowerShell 5.1 to misparse the entire file. PS 5.1 defaults to ANSI encoding for BOM-less UTF-8 files, causing multi-byte UTF-8 sequences to be misinterpreted as string terminators.

Fixes applied:
1. Replaced all Unicode box-drawing characters with ASCII equivalents (+, |, =, -)
2. Replaced Unicode arrows and triangle with ASCII (->>, ->)
3. Replaced em-dash with ASCII dash
4. Used [char]124 for pipe character in state file entries to avoid ambiguity
5. Restructured main loop try/catch with proper indentation
6. Converted file to CRLF line endings
7. Added syntax validation test and Unicode-free test to test suite

## Outcome

- Impact: watcher.ps1 now parses and runs without any syntax errors on PowerShell 5.1
- Tests: 14/14 pass including new syntax validation and Unicode-free checks
- Files: 2 files modified
- Next prompts: Test full watcher operation with file monitoring
- Reflection: PowerShell 5.1 reads BOM-less UTF-8 as ANSI - Unicode in strings causes cascading parse failures

## Evaluation notes (flywheel)

- Failure modes observed: Unicode chars in PS 5.1 BOM-less UTF-8 cause phantom string terminator errors far from actual problem location
- Graders run and results (PASS/FAIL): 14/14 PASS
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): Add UTF-8 BOM to PowerShell scripts as alternative to ASCII-only approach
