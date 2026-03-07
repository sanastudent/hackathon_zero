---
id: "074"
title: Odoo Confirm Invoice 3
stage: general
date: 2026-03-08
surface: agent
model: claude-sonnet-4-6
feature: none
branch: 005-twitter-integration
user: User
command: odoo_confirm_invoice
labels: ["odoo","invoice","confirm","watcher"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files: []
tests:
  - odoo_confirm_invoice: PASS (state=posted, INV/2026/00002)
---

## Prompt

Use odoo_confirm_invoice invoice_id=3

## Response snapshot

Called odoo_confirm_invoice(invoice_id=3).
Result: success=true, invoice_name=INV/2026/00002, state=posted
URL: http://localhost:8069/web#id=3&model=account.move&view_type=form

## Outcome

- ✅ Impact: Invoice INV/2026/00002 posted in Odoo; no longer editable without credit note
- 🧪 Tests: odoo_confirm_invoice PASS
- 📁 Files: none
- 🔁 Next prompts: none required
- 🧠 Reflection: Clean confirm; draft → posted in one call

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results (PASS/FAIL): PASS
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): odoo_get_invoice to verify full posted state
