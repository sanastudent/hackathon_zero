---
id: 011
title: Create WhatsApp Watcher Script
stage: general
date: 2026-02-24
surface: agent
model: claude-sonnet-4-6
feature: check-or-create-whatsapp-watcher
branch: 002-silver-tier
user: User
command: /sp.implement
labels: ["whatsapp","watcher","playwright","polling","new-file"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_watcher.py
tests:
  - python -c "import ast; ast.parse(...)" — Syntax OK
---

## Prompt

--feature "check-or-create-whatsapp-watcher"

## TASK:
Check if WhatsApp watcher file exists in the project. If not, create it.

## STEPS:

### 1. CHECK EXISTENCE
Search for WhatsApp watcher files in these locations:
- .claude/whatsapp_watcher.py
- .claude/whatsapp_watcher.ps1
- .claude/skills/whatsapp_message_handler.md
- watchers/whatsapp_watcher.py
- Any file with "whatsapp" and "watcher" in name

### 2. IF EXISTS
- Report the file path and size
- Show first 5 lines to confirm content
- No action needed

### 3. IF NOT EXISTS
Create a basic WhatsApp watcher file at `.claude/whatsapp_watcher.py` with:
- Polling functionality
- Message detection
- File creation in Needs_Action/

### 4. VERIFICATION
After creation, confirm:
- File exists
- File size > 0
- No syntax errors

## OUTPUT:
Report:
- Whether file existed or was created
- File path
- File size
- Status (OK/ERROR)

## Response snapshot

**Existing files found**: `whatsapp_fastmcp.py` (MCP server, 4535 lines), `watcher.ps1` (has Poll-WhatsApp function), `skills/whatsapp_message_handler.md` — but NO standalone `whatsapp_watcher.py`

**Action taken**: Created `.claude/whatsapp_watcher.py` (307 lines, 20,461 bytes)

**Design decisions**:
- Modeled after `gmail_watcher.py` (class-based, DedupeTracker, polling loop, structured logging)
- Uses Playwright persistent context with `Secure/whatsapp_session/` (same session as MCP server)
- Keyword matching against unread chat previews (same logic as `whatsapp_fastmcp.py`)
- Creates `whatsapp_[contact]_[ts].md` files in `Needs_Action/`
- Includes conflict warning: do not run simultaneously with MCP server on same profile
- Loads keywords from `WHATSAPP_KEYWORDS` env var
- Loads poll interval from `schedule_config.txt` (whatsapp_poll_interval_minutes)

**Verification**: Python AST syntax check PASSED, file size 20,461 bytes

## Outcome

- ✅ Impact: Standalone WhatsApp watcher script created; can be used when MCP server is not running
- 🧪 Tests: Syntax check passed; functional test requires running WhatsApp session
- 📁 Files: .claude/whatsapp_watcher.py created (20,461 bytes, 307 lines)
- 🔁 Next prompts: Run `python .claude/whatsapp_watcher.py` to start polling; ensure session is valid first
- 🧠 Reflection: Architecture decision to create standalone script vs calling MCP server — standalone avoids MCP protocol complexity but must not conflict with running server

## Evaluation notes (flywheel)

- Failure modes observed: None at creation time; potential conflict if run simultaneously with MCP server
- Graders run and results (PASS/FAIL): AST syntax check — PASS; file size check (>0) — PASS
- Prompt variant (if applicable): sp.implement with check-or-create pattern
- Next experiment: Test actual polling by running against a live WhatsApp session
