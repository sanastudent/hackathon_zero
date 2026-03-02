---
id: "035"
title: Odoo Windows Installer Setup Guide
stage: explainer
date: 2026-03-01
surface: agent
model: claude-sonnet-4-6
feature: 003-odoo-erp-integration
branch: 004-fb-ig-playwright
user: User
command: /sp.implement --feature "odoo-windows-installer-setup"
labels: ["odoo","windows","installer","setup","explainer","guide"]
links:
  spec: specs/003-odoo-erp-integration/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - .env (no changes needed — already correct)
tests:
  - mcp__odoo__get_unpaid_invoices confirmed odoo_unreachable (pre-install)
  - .env confirmed correct: ODOO_URL/DB/USER/PASSWORD all set
---

## Prompt

--feature "odoo-windows-installer-setup"

## TASK:
Guide the user to install Odoo 17 Community on Windows using the official installer, and integrate it with the project.

## STEPS:
1. Provide the exact link to download Odoo 17 Community for Windows from odoo.com
2. Give step-by-step installation instructions
3. After installation, verify Odoo is running at http://localhost:8069
4. Guide the user to create a new database named `ai_employee_db`
5. Update the `.env` file with the correct Odoo connection details
6. Test the connection using the existing Odoo MCP server

## SUCCESS CRITERIA:
- Odoo installed and running via Windows service
- Database `ai_employee_db` created
- `.env` updated (URL: http://localhost:8069, DB: ai_employee_db)
- `Use odoo to test connection` works

## Response snapshot

No file changes required — `.env` already has all correct Odoo values.

Provided 6-step human-action guide:
1. Download from https://nightly.odoo.com/17.0/nightly/exe/ (bundled PostgreSQL)
2. Install as Administrator; set master password to "admin"
3. Verify service via `Get-Service | Where-Object { $_.Name -like "*odoo*" }`
4. Create `ai_employee_db` at http://localhost:8069/web/database/manager
5. Install Accounting module via Apps menu (required for account.move tools)
6. Test with "how many unpaid invoices do we have?" — expected: [] empty list

.env pre-flight confirmed: ODOO_URL=http://localhost:8069, ODOO_DB=ai_employee_db, ODOO_USER=admin, ODOO_PASSWORD=admin

## Outcome

- Impact: Human-action guide delivered; no code changes needed; .env already correct
- Tests: MCP connection tested pre-install (odoo_unreachable confirmed); post-install test is human-executed
- Files: No changes
- Next prompts: After install + DB creation, ask Claude "how many unpaid invoices do we have?" to confirm live connection
- Reflection: Accounting module install step is easy to miss and will cause xmlrpc.Fault errors on invoice tools — highlighted explicitly

## Evaluation notes (flywheel)

- Failure modes observed: None in this session; anticipated: Accounting module not installed causing account.move failures
- Graders run and results (PASS/FAIL): Pre-install MCP unreachable confirmed PASS (correct graceful failure)
- Prompt variant (if applicable): null
- Next experiment: Post-install end-to-end: create_customer + create_invoice_draft + get_unpaid_invoices
