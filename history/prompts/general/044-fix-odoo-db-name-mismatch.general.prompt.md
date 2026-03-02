---
id: "044"
title: Fix Odoo DB Name Mismatch
stage: general
date: 2026-03-02
surface: agent
model: claude-sonnet-4-6
feature: fix-odoo-database-user-mismatch
branch: 004-fb-ig-playwright
user: User
command: /sp.implement --feature "fix-odoo-database-user-mismatch"
labels: ["odoo","postgresql","mcp","config","fix"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .env
tests:
  - mcp__odoo__get_unpaid_invoices (manual MCP call — pending restart)
---

## Prompt

--feature "fix-odoo-database-user-mismatch"

## PROBLEM:
Odoo MCP failing with "database ai_employee_db does not exist". .env shows ODOO_DB=ai_employee_db but PostgreSQL has no such database.

## SUSPECTED ROOT CAUSE:
- Odoo installed with default user 'openpg' (or 'odoo')
- .env has ODOO_USER=ai_employee but this user may not exist in PostgreSQL
- Database not created for this user

## TASKS:
1. Check PostgreSQL Users and Databases
2. Create Missing User and Database (if needed)
3. Update Odoo Config if Needed
4. Restart Odoo Service
5. Verify MCP works

## Response snapshot

Root cause identified as a simple name mismatch in .env vs actual PostgreSQL database name.

**Findings:**
- Odoo config (`odoo.conf`) uses `db_user = openpg` / `db_password = openpgpwd`
- PostgreSQL has database named `ai_employee` (not `ai_employee_db`)
- Odoo web admin user login is `rsana6448@gmail.com` (not `ai_employee`)
- Both Odoo service and PostgreSQL service are Running

**Fix applied to `.env`:**
- `ODOO_DB`: `ai_employee_db` → `ai_employee`
- `ODOO_USER`: `ai_employee` → `rsana6448@gmail.com`

**Pending:** User must restart Claude Code to reload MCP subprocess with updated env vars.

## Outcome

- ✅ Impact: .env corrected with accurate DB name and Odoo admin user login
- 🧪 Tests: MCP call still returns cached error — requires Claude Code restart to verify
- 📁 Files: .env updated (2 lines changed)
- 🔁 Next prompts: Restart Claude Code, then re-test get_unpaid_invoices
- 🧠 Reflection: MCP server subprocess caches env vars at startup — .env changes require process restart. Also: Odoo installer creates db named without `_db` suffix by default.

## Evaluation notes (flywheel)

- Failure modes observed: MCP server process caches env at startup; .env edit alone is insufficient
- Graders run and results (PASS/FAIL): Manual MCP call FAIL (expected — cached process)
- Prompt variant (if applicable): null
- Next experiment: Confirm fix works after Claude Code restart
