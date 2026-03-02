---
id: "046"
title: Fix Odoo account.move module missing
stage: general
date: 2026-03-02
surface: agent
model: claude-sonnet-4-6
feature: fix-odoo-account-move-error
branch: 004-fb-ig-playwright
user: rsana6448@gmail.com
command: /sp.implement --feature fix-odoo-account-move-error
labels: ["odoo","accounting","module-install","xml-rpc","debugging"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - (no files modified - fix applied via XML-RPC to live Odoo instance)
tests:
  - Direct XML-RPC account.move search_read query - PASS (0 unpaid invoices, empty DB)
  - MCP get_unpaid_invoices tool call - PASS (returned empty list, no error)
---

## Prompt

```text
--feature "fix-odoo-account-move-error"

## PROBLEM:
Odoo Accounting module installed but "Object account.move doesn't exist" error.

## FIXES:
1. Restart Odoo service
2. Upgrade Accounting module
3. Verify tables in PostgreSQL
4. Test with simple query
```

## Response snapshot

Root cause identified via XML-RPC diagnostics:

1. Odoo 17.0 was running at localhost:8069 (not via Docker - Docker Desktop was offline)
2. Authentication succeeded (uid=2) for db=ai_employee
3. `ir.module.module` query revealed `account` module state=`uninstalled` (id=1)
4. Called `button_immediate_install` on module id=1 via XML-RPC
5. Module installed in <5 seconds (state changed to `installed`)
6. Verified `account.move` query returns 0 results (empty DB, no error)
7. MCP `get_unpaid_invoices` tool now returns empty list cleanly

## Outcome

- ✅ Impact: Odoo Accounting module (`account`) installed in `ai_employee` database. All MCP tools using `account.move` now functional.
- 🧪 Tests: Direct XML-RPC query and MCP tool both pass; 0 unpaid invoices (fresh database)
- 📁 Files: No files modified - fix was applied live via XML-RPC call to Odoo
- 🔁 Next prompts: Create test invoices to verify full CRUD flow; check `account_accountant` module for advanced features
- 🧠 Reflection: "Object X doesn't exist" in Odoo XML-RPC = module not installed, not a connection or permission issue. Always check `ir.module.module` state first.

## Evaluation notes (flywheel)

- Failure modes observed: Misleading error message ("Object account.move doesn't exist") suggested table/schema issue but was actually a missing module
- Graders run and results (PASS/FAIL): XML-RPC query PASS, MCP tool PASS
- Prompt variant (if applicable): null
- Next experiment (smallest change to try): Install `account_accountant` for full accounting features if needed
