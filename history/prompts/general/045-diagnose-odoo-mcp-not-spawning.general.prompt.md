---
id: "045"
title: Diagnose Odoo MCP Not Spawning
stage: general
date: 2026-03-02
surface: agent
model: claude-sonnet-4-6
feature: diagnose-odoo-mcp-spawning-issue
branch: 004-fb-ig-playwright
user: User
command: /sp.implement --feature "diagnose-odoo-mcp-spawning-issue"
labels: ["odoo","mcp","debugging","spawn","session"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/odoo_mcp.py
  - .env
  - .mcp.json
tests:
  - Manual MCP handshake test (PASS)
  - mcp__odoo__get_unpaid_invoices (pending new session)
---

## Prompt

--feature "diagnose-odoo-mcp-spawning-issue"

Odoo MCP server is not spawning despite .env fixed, .mcp.json entry exists, other MCPs work fine. Diagnose root cause and fix.

## Response snapshot

**Root cause found via Claude Code debug log** (`~/.claude/debug/<session-id>.txt`):

1. Odoo MCP DID spawn at session start (16:02:52 UTC) with old `DB=ai_employee_db` (before .env was fixed)
2. After killing the process, Claude Code has no auto-respawn mechanism for killed MCP servers
3. "Restarting Claude Code" (closing window) reconnects to existing processes — does NOT spawn new ones
4. All other MCPs (gmail, whatsapp, facebook, instagram) kept same PIDs across all "restarts"

**Key debug log entry:**
```
MCP server "odoo" stderr: Starting Odoo FastMCP server (DB=ai_employee_db)
MCP server "odoo": Successfully connected to undefined server in 5036ms
```

**Fixes applied:**
- `.env`: ODOO_DB=ai_employee, ODOO_USER=rsana6448@gmail.com
- `odoo_mcp.py`: changed `if _k not in os.environ` to always override from .env
- `.mcp.json`: reverted to clean format (added env vars caused spawning issue)

**Resolution:** Open new terminal, run `claude` fresh to get new session ID. Odoo MCP will spawn fresh.

## Outcome

- ✅ Impact: Root cause identified — session-level MCP process lifecycle, not a config bug
- 🧪 Tests: Manual MCP handshake confirmed server works (DB=ai_employee)
- 📁 Files: odoo_mcp.py patched to always read .env; .env and .mcp.json verified correct
- 🔁 Next prompts: Start new Claude Code session, test get_unpaid_invoices
- 🧠 Reflection: Claude Code debug log at ~/.claude/debug/<session-id>.txt is the key diagnostic tool for MCP issues. MCP processes survive window close/reopen but not true process restart. Always check debug log first for MCP spawning problems.

## Evaluation notes (flywheel)

- Failure modes observed: Killing MCP process mid-session causes permanent tool unavailability for that session
- Graders run and results (PASS/FAIL): Handshake test PASS; functional test pending
- Prompt variant (if applicable): null
- Next experiment: Verify Odoo MCP spawns correctly in fresh session
