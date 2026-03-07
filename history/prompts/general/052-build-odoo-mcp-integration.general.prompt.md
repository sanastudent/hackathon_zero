---
id: 052
title: Build Odoo MCP Integration
stage: general
date: 2026-03-04
surface: agent
model: claude-sonnet-4-6
feature: none
branch: gold-tier-phase2-social
user: rsana6448@gmail.com
command: "Build the odoo_mcp.py integration"
labels: ["odoo","mcp","invoice","erp","integration"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/odoo_mcp.py
tests:
  - python -m py_compile .claude/odoo_mcp.py
  - xmlrpc.client authenticate -> UID 2 (PASS)
  - Income account lookup -> Sales Income id=44 (PASS)
  - Partner auto-create -> Video Test Customer id=8 (PASS)
  - Invoice draft create -> id=2, state=draft, total=150.0 (PASS)
---

## Prompt

Build the odoo_mcp.py integration. Use these Odoo connection details:
- URL: http://localhost:8069
- Database: ai_employee
- Username: rsana6448@gmail.com
- Password: admin

Then create invoice draft partner_name="Video Test Customer" amount=150 description="Video capture test invoice"

## Response snapshot

Built `.claude/odoo_mcp.py` — a FastMCP server matching the Gmail/WhatsApp pattern with 7 tools:
- `odoo_health_check` — connectivity + auth check
- `odoo_create_invoice` — create customer invoice draft (auto-creates partner)
- `odoo_list_invoices` — list with state/partner filters
- `odoo_get_invoice` — full detail + line items
- `odoo_confirm_invoice` — post/validate draft invoice
- `odoo_list_partners` — search customers
- `odoo_create_partner` — create new partner

Uses `xmlrpc.client` (stdlib, no extra deps beyond `mcp[cli]`).
Reads credentials from `.env` (ODOO_URL, ODOO_DB, ODOO_USER, ODOO_PASSWORD already set).
`.mcp.json` entry was pre-existing and now resolves correctly.

Invoice created: id=2, partner="Video Test Customer" (id=8, auto-created),
amount=150.0, account="Sales Income" (3111001), state=draft.
URL: http://localhost:8069/web#id=2&model=account.move&view_type=form

## Outcome

- OK Impact: Odoo is now a first-class MCP integration; invoice automation is live
- OK Tests: syntax check, XML-RPC connectivity, income account lookup, partner creation, invoice creation all passed
- OK Files: .claude/odoo_mcp.py created (360 lines)
- Next prompts: odoo_confirm_invoice, odoo_list_invoices, add payment registration tool
- Reflection: Odoo 17 income account_type='income' found cleanly; partner auto-create pattern matches WhatsApp/Gmail conventions

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results (PASS/FAIL): syntax PASS, connectivity PASS, e2e invoice PASS
- Prompt variant (if applicable): none
- Next experiment: add odoo_register_payment tool for closing invoices
