---
id: "029"
title: Odoo ERP Integration Spec
stage: spec
date: 2026-02-25
surface: agent
model: claude-sonnet-4-6
feature: 003-odoo-erp-integration
branch: 003-odoo-erp-integration
user: User
command: /sp.specify --tier gold --feature "odoo-erp-integration"
labels: ["odoo", "erp", "finance", "invoice", "approval-workflow", "gold-tier", "spec"]
links:
  spec: specs/003-odoo-erp-integration/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/003-odoo-erp-integration/spec.md
  - specs/003-odoo-erp-integration/checklists/requirements.md
tests:
  - Spec quality checklist - all 14 items PASS
  - No [NEEDS CLARIFICATION] markers - PASS
  - All mandatory sections present - PASS
  - Success criteria are technology-agnostic - PASS
---

## Prompt

--tier gold --feature "odoo-erp-integration"

## Gold Tier Feature: Odoo ERP Integration

### Overview
Add Odoo Community ERP as an MCP server for accounting and business management, building on Silver Tier's infrastructure.

### 1. Odoo MCP Server
Create `odoo_mcp.py` using FastMCP with these tools:
- `create_invoice_draft(partner_name, amount, description, email)` → draft invoice
- `get_unpaid_invoices()` → list of unpaid invoices
- `get_weekly_revenue()` → calculate current week revenue
- `create_customer(name, email, phone, address)` → create/update customer
- `categorize_expense(transaction_id, category)` → assign expense category
- `match_payment_to_invoice(description, amount, date)` → find matching invoice

### 2. Finance Watcher
Enhance `finance_watcher.py` to:
- Monitor bank transactions (CSV/API)
- Create `.md` files in `Needs_Action/` for new transactions
- Format: `bank_YYYYMMDD_amount_category.md`

### 3. Agent Skills (3 new)
- `odoo_invoice_handler.md` - Process transactions → create/invoice
- `odoo_expense_tracker.md` - Categorize expenses
- `odoo_customer_matcher.md` - Match transaction descriptions to customers

### 4. Approval Workflow
- All invoice creations → DRAFT in Odoo
- Create approval file: `Pending_Approval/[AWAITING]_invoice_*.md`
- On approval → post invoice, move to `Done/[POSTED]_*.md`
- Log all actions to `Logs/actions.log`

### 5. Dashboard Integration
Update `Dashboard.md` with:
- Total unpaid invoices
- Weekly revenue
- Recent transactions (last 5)
- Odoo connection status

### 6. Constitution Compliance
- Human-in-the-Loop: All financial actions require approval
- MCP-First: Odoo as MCP server
- Audit Everything: Log all operations
- Fail Safely: Queue transactions if Odoo down

### Technical Stack
- Odoo 19 Community (localhost:8069)
- JSON-RPC via `xmlrpc.client`
- Environment: `.env` with ODOO_URL, ODOO_DB, ODOO_USER, ODOO_PASSWORD
- Local-first development

### Success Criteria
- Bank transaction → detected → invoice created (draft)
- Approval workflow working
- Dashboard shows financial metrics
- All actions logged
- Human approval required for posting

## Response snapshot

Generated full Gold Tier specification for Odoo ERP Integration.

**Branch created**: `003-odoo-erp-integration` (via create-new-feature.ps1 — script errored on description parsing but branch and spec file were successfully created)

**Spec written**: `specs/003-odoo-erp-integration/spec.md` with:
- 5 user stories (P1–P5): Bank Transaction to Draft Invoice, Human Approval Gating, Financial Dashboard, Expense Categorization, Payment-to-Invoice Matching
- 8 edge cases covering duplication, offline state, partial matches, malformed CSV, concurrency
- 15 functional requirements (FR-001 through FR-015)
- 6 key entities: Bank Transaction, Invoice, Expense Record, Approval Request, Customer, Payment Match
- 8 success criteria (SC-001 through SC-008) all measurable and technology-agnostic
- Assumptions section: CSV-only bank integration, fixed expense categories, local accounting system, Silver Tier approval file pattern, single currency

**Checklist created**: `specs/003-odoo-erp-integration/checklists/requirements.md` — all 14 items PASS

**No [NEEDS CLARIFICATION] markers**: Reasonable defaults applied throughout; assumptions documented.

## Outcome

- Impact: Full Gold Tier Odoo ERP Integration spec written and validated; ready for /sp.plan
- Tests: Spec quality checklist all 14 items PASS; no implementation details found; all mandatory sections complete
- Files: specs/003-odoo-erp-integration/spec.md (full spec), specs/003-odoo-erp-integration/checklists/requirements.md
- Next prompts: /sp.plan for Odoo ERP Integration to generate architecture and task breakdown
- Reflection: create-new-feature.ps1 errored on description parsing (likely space-splitting on the long feature description arg) but core outputs (branch + empty spec file) were created; spec was written agent-natively. Consider quoting or escaping strategy for future long descriptions.

## Evaluation notes (flywheel)

- Failure modes observed: create-new-feature.ps1 "positional parameter" error when feature description contains spaces and special markdown — script received description as multiple args instead of one
- Graders run and results (PASS/FAIL): spec quality checklist 14/14 PASS; no NEEDS CLARIFICATION markers PASS; all mandatory sections PASS; technology-agnostic success criteria PASS
- Prompt variant (if applicable): null
- Next experiment: Pass feature description via temp file or heredoc to avoid shell arg parsing issues in create-new-feature.ps1
