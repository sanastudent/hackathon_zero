---
id: "030"
title: Odoo ERP Integration Plan
stage: plan
date: 2026-02-25
surface: agent
model: claude-sonnet-4-6
feature: 003-odoo-erp-integration
branch: 003-odoo-erp-integration
user: User
command: /sp.plan
labels: ["odoo", "erp", "fastmcp", "finance-watcher", "approval-workflow", "data-model", "contracts", "plan"]
links:
  spec: specs/003-odoo-erp-integration/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/003-odoo-erp-integration/plan.md
  - specs/003-odoo-erp-integration/research.md
  - specs/003-odoo-erp-integration/data-model.md
  - specs/003-odoo-erp-integration/quickstart.md
  - specs/003-odoo-erp-integration/contracts/odoo-mcp-tools.md
tests:
  - Constitution Check - all 5 gates PASS
  - update-agent-context.ps1 - SUCCESS
  - All 6 plan artifacts exist - PASS
---

## Prompt

/sp.plan (no additional input — planning the Odoo ERP Integration feature spec)

## Response snapshot

Executed full `/sp.plan` workflow for `003-odoo-erp-integration`.

**Setup**: `setup-plan.ps1 -Json` ran successfully — plan.md template copied, paths resolved.

**Constitution Check — ALL GATES PASS**:
- Principle I (Human-in-the-Loop): All invoice postings gated through `Pending_Approval/` ✅
- Principle II (MCP-First): Odoo as FastMCP server (`odoo_mcp.py`) ✅
- Principle III (Progressive Autonomy): Additive only; Silver Tier unchanged ✅
- Principle IV (Audit Everything): All 6 MCP tools log to `Logs/actions.log` ✅
- Principle V (Fail Safely): Offline queue in `Needs_Action/queued/`, single retry ✅

**Phase 0 — research.md** (7 decisions resolved):
1. Odoo 19 XML-RPC via `xmlrpc.client` (stdlib, zero new deps)
2. FastMCP pattern identical to `gmail_fastmcp.py`
3. CSV flexible column detection (Date/Amount/Description variants)
4. 9-category keyword expense classifier (default: Uncategorized)
5. Approval file format extending existing Silver Tier pattern
6. Dashboard `## Financial Overview` section (regenerated on demand)
7. `Needs_Action/queued/` file-based offline queue strategy

**Phase 1 — Design Artifacts**:
- `data-model.md`: 6 entities (BankTransaction, Invoice, ExpenseRecord, ApprovalRequest, Customer, PaymentMatch) with state transitions, field types, persistence locations
- `contracts/odoo-mcp-tools.md`: Full contracts for all 6 MCP tools with inputs, outputs, error codes, logging contract
- `quickstart.md`: 6 integration scenarios (Odoo connection test, full CSV → draft → approval → posted flow, offline/queued recovery, dashboard update, expense re-categorization, payment matching)
- `plan.md`: Complete implementation plan with 5 phases, component designs, project structure, risk analysis

**Technical Context**:
- Language: Python (stdlib-only additions — `xmlrpc.client`, `csv`, `hashlib`)
- No new pip dependencies required
- New files: `odoo_mcp.py`, `finance_watcher.py`, 3 agent skills
- New dirs: `Bank_Statements/`, `Needs_Action/queued/`, `Needs_Action/errors/`
- New `.mcp.json` entry: `"odoo"` server
- `.env` extensions: `ODOO_URL`, `ODOO_DB`, `ODOO_USER`, `ODOO_PASSWORD`

**Agent context updated** via `update-agent-context.ps1` — CLAUDE.md extended with Odoo/xmlrpc.client/FastMCP context.

**ADR suggestions**:
- `xmlrpc.client` vs third-party Odoo client — run `/sp.adr odoo-client-library-choice`
- File-based approval workflow for financial actions — run `/sp.adr financial-approval-mechanism`

## Outcome

- Impact: Complete implementation plan for Gold Tier Odoo ERP Integration; all 6 Phase 0/1 artifacts generated; ready for /sp.tasks
- Tests: Constitution Check all 5 gates PASS; update-agent-context.ps1 SUCCESS; all artifacts exist at expected paths
- Files: plan.md, research.md, data-model.md, quickstart.md, contracts/odoo-mcp-tools.md (5 files created/updated)
- Next prompts: /sp.tasks to generate implementation task breakdown; /sp.adr for architectural decisions
- Reflection: No NEEDS CLARIFICATION in research — spec was complete enough to resolve all technical decisions from context. Zero new pip dependencies is a clean constraint that simplifies deployment.

## Evaluation notes (flywheel)

- Failure modes observed: PHR was initially omitted (fixed on second /sp.plan invocation)
- Graders run and results (PASS/FAIL): Constitution check 5/5 PASS; artifact existence PASS; agent context update PASS
- Prompt variant (if applicable): null
- Next experiment: Run /sp.tasks to generate granular implementation tasks
