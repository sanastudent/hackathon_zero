---
id: 001
title: Fix Gmail JSON Parse Error
stage: green
date: 2026-02-23
surface: agent
model: claude-sonnet-4-6
feature: fix-gmail-json-parse
branch: 002-silver-tier
user: User
command: /sp.implement --feature "fix-gmail-json-parse"
labels: ["bugfix","gmail","json","watcher","ps1"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/watcher.ps1
tests:
  - manual: Poll-Gmail with Claude returning "No." should log "No unread messages" and return cleanly
---

## Prompt

--feature "fix-gmail-json-parse"

## PROBLEM:
Gmail poll error: "Invalid JSON primitive: No." -- Claude CLI returning non-JSON text.

## FIX:
1. Update watcher.ps1:210-222 to handle non-JSON responses better
2. Add multiple regex patterns to extract JSON
3. If no JSON found, log raw response for debugging
4. Add fallback: if response starts with "No.", treat as empty result

## Response snapshot

Updated `.claude/watcher.ps1` lines 214-243 (Poll-Gmail function):

1. **Plain-text negative fallback** (lines 217-225): Matches "No.", "No unread", "There are no", "You have no" with case-insensitive regex. Logs "No unread messages (plain-text response)" and returns cleanly without calling ConvertFrom-Json.

2. **Multiple JSON extraction patterns** (lines 227-234):
   - Pattern 1: markdown fences (```json ... ```)
   - Pattern 2: object containing "messages" key (nested-brace-aware regex)
   - Pattern 3: any JSON object fallback ({...})

3. **JSON shape guard** (lines 236-241): If $jsonStr still does not start with `{`, logs the raw response (up to 120 chars visible, 80 in log) and returns cleanly instead of crashing.

All added strings are ASCII-only to avoid PS 5.1 BOM/encoding parse errors.

## Outcome

- Impact: Eliminates "Invalid JSON primitive: No." crash in Poll-Gmail; watcher continues polling without error
- Tests: Manual - run watcher while Gmail MCP not configured; Claude will return "No." which is now handled gracefully
- Files: .claude/watcher.ps1 (lines 214-243 replaced)
- Next prompts: Monitor logs to confirm clean polling; consider adding similar guard to WhatsApp polling
- Reflection: Root cause was Claude CLI returning natural-language "No." when inbox is empty or MCP not available; guard now covers all non-JSON response shapes

## Evaluation notes (flywheel)

- Failure modes observed: ConvertFrom-Json throws on non-JSON string; no guard existed before parsing
- Graders run and results (PASS/FAIL): Not run (manual verification)
- Prompt variant (if applicable): null
- Next experiment: Add similar JSON guard to WhatsApp message polling path
