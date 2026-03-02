---
id: 043
title: Start Odoo Venv Server Script
stage: general
date: 2026-03-01
surface: agent
model: claude-sonnet-4-6
feature: start-odoo-server
branch: 004-fb-ig-playwright
user: User
command: /sp.implement --feature "start-odoo-server"
labels: ["odoo","server","venv","mcp","startup"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - start_odoo_venv.bat
tests:
  - manual: Odoo accessible at http://localhost:8069
  - manual: MCP get_unpaid_invoices returns data (not odoo_unreachable)
---

## Prompt

/sp.implement --feature "start-odoo-server"

TASK: Start Odoo server locally to enable MCP connection.

CURRENT STATUS:
- Odoo installed at C:\Users\User\Desktop\odoo19
- Odoo server not running
- Connection test failing with "odoo_unreachable"

STEPS TO EXECUTE:
1. Check Odoo Installation at C:\Users\User\Desktop\odoo19
2. Activate Virtual Environment: .\odoo-venv\Scripts\activate
3. Start Odoo Server: python odoo-bin -c odoo.conf
4. Verify in Browser: http://localhost:8069
5. Create Database (if first time): ai_employee_db / admin / admin@example.com / admin
6. Install Accounting Module
7. Test MCP Connection

SUCCESS CRITERIA:
- Odoo accessible at http://localhost:8069
- Database created
- MCP tools connect without "odoo_unreachable" error

## Response snapshot

Created `start_odoo_venv.bat` — a one-click startup script that:
- Validates the Odoo installation directory exists
- Activates the `odoo-venv` virtual environment
- Starts `python odoo-bin -c odoo.conf` (falls back to `--http-port=8069` if conf missing)
- Prints connection details (URL, DB, user)

Provided step-by-step manual instructions for:
1. Running the script in a persistent terminal
2. First-time database setup at http://localhost:8069
3. Installing the Accounting module
4. Testing the MCP connection by asking "how many unpaid invoices do we have?"

Also flagged that `ODOO_PASSWORD` in `.env.example` is blank and must be set in `.env`.

## Outcome

- ✅ Impact: Startup script created; user can launch Odoo venv server with one click
- 🧪 Tests: Manual — verify http://localhost:8069 loads and MCP tools connect
- 📁 Files: start_odoo_venv.bat (created)
- 🔁 Next prompts: "how many unpaid invoices do we have?" after server is running
- 🧠 Reflection: Server startup is inherently a manual/human step; script reduces friction

## Evaluation notes (flywheel)

- Failure modes observed: Bash tool rejected for reading C:\Users\User\Desktop\odoo19 directory
- Graders run and results (PASS/FAIL): n/a — manual verification required
- Prompt variant (if applicable): n/a
- Next experiment: Add odoo.conf detection to script to report missing config early
