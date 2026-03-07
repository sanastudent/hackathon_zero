---
id: "073"
title: Odoo Create Invoice Watcher Test
stage: general
date: 2026-03-08
surface: agent
model: claude-sonnet-4-6
feature: none
branch: 005-twitter-integration
user: User
command: odoo_create_invoice
labels: ["odoo","invoice","automation","watcher"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files: []
tests:
  - odoo_health_check: PASS (connected, authenticated, Odoo 17.0)
  - odoo_create_invoice: PASS (invoice_id=3, state=draft)
---

## Prompt

Use odoo_create_invoice partner_name="Video Test Customer" amount=250 description="Test invoice for watcher"

## Response snapshot

1. Checked Odoo health — connected, authenticated, Odoo 17.0
2. Called odoo_create_invoice: partner_name="Video Test Customer", amount=250, description="Test invoice for watcher"
3. Result: invoice_id=3, partner_id=8, state=draft
4. URL: http://localhost:8069/web#id=3&model=account.move&view_type=form

## Outcome

- ✅ Impact: Draft invoice created in Odoo for Video Test Customer, $250
- 🧪 Tests: odoo_health_check PASS, odoo_create_invoice PASS
- 📁 Files: none
- 🔁 Next prompts: odoo_confirm_invoice invoice_id=3 to post it
- 🧠 Reflection: Clean happy path; partner auto-created as ID 8

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results (PASS/FAIL): all PASS
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): confirm invoice and verify state changes to posted
