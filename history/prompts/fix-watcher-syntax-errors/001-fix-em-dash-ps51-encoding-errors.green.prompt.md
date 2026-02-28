---
id: 001
title: Fix Em Dash PS51 Encoding Errors
stage: green
date: 2026-02-23
surface: agent
model: claude-sonnet-4-6
feature: fix-watcher-syntax-errors
branch: 002-silver-tier
user: User
command: /sp.implement --feature "fix-watcher-syntax-errors"
labels: ["ps51","encoding","syntax","bugfix","watcher","ascii"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/watcher.ps1
tests:
  - automated: PS AST parser reports 0 errors (PASS confirmed)
---

## Prompt

--feature "fix-watcher-syntax-errors"

## PROBLEM:
watcher.ps1 has syntax errors after debug logging addition.
The user reported: `${pollMs}ms` and `$size bytes` as symptoms; missing closing braces and try-catch.

## Response snapshot

### Root Cause
Three em dash characters (U+2014, UTF-8: 0xE2 0x80 0x94) in comment/string lines were introduced during the previous debug logging session. PS 5.1 reads BOM-less UTF-8 files as Windows-1252 ANSI, where byte 0x94 is the right double quotation mark `"`. This closed the string literal at line 293 mid-string, causing all subsequent cascading errors (50+ parse errors from L291 through end of file).

- Line 15 (comment): `# Load .env file -- strips...` (was `—`)
- Line 213 (comment): `# Credentials are loaded -- MCP server is ready` (was `—`)
- Line 293 (string): `"...check https://mail.google.com - ensure..."` (was `—`)

Line 293 was the critical failure: the `—` (bytes E2 80 94) inside a double-quoted string caused 0x94 to close the string, making `ensure email is UNREAD and in INBOX.` parse as unquoted tokens.

### Fix
Replaced all 3 em dashes with `--` (ASCII hyphen-hyphen) or `-` (single hyphen):
- Line 15: `—` -> `--`
- Line 213: `—` -> `--`
- Line 293: `—` -> `-`

### Validation
- Python byte scan: ALL CLEAN (0 non-ASCII bytes remaining)
- PS AST parser: PASS: 0 syntax errors

## Outcome

- Impact: watcher.ps1 is syntactically valid; all 50+ cascading errors resolved by fixing 3 non-ASCII characters
- Tests: PS AST parser confirms 0 errors
- Files: .claude/watcher.ps1 (3 line edits: lines 15, 213, 293)
- Next prompts: Restart watcher and verify [Gmail][DEBUG] lines appear on next poll
- Reflection: PS 5.1 ANSI misread is a recurring footgun -- always use Python byte scan before committing PS files; em dashes in string literals are especially dangerous as 0x94 in Windows-1252 is a closing quote

## Evaluation notes (flywheel)

- Failure modes observed: Em dash in PS string literal closes string in PS 5.1 ANSI mode
- Graders run and results (PASS/FAIL): PS AST parser PASS
- Prompt variant (if applicable): null
- Next experiment: Add a pre-commit byte-scan check or enforce UTF-8 BOM on watcher.ps1
