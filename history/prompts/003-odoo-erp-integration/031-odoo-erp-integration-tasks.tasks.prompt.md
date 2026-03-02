---
id: "031"
title: Odoo ERP Integration Tasks
stage: tasks
date: 2026-02-25
surface: agent
model: claude-sonnet-4-6
feature: 003-odoo-erp-integration
branch: 003-odoo-erp-integration
user: User
command: /sp.tasks
labels: ["odoo", "erp", "tasks", "finance-watcher", "mcp-tools", "agent-skills", "approval-workflow"]
links:
  spec: specs/003-odoo-erp-integration/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/003-odoo-erp-integration/tasks.md
tests:
  - Task format validation - all 36 tasks use correct [ID] [P?] [Story] Description format - PASS
  - All 5 user stories have dedicated phases - PASS
  - All tasks include exact file paths - PASS
  - No automated test tasks (not requested in spec) - PASS
---

## Prompt

/sp.tasks (no additional input)

## Response snapshot

Generated `specs/003-odoo-erp-integration/tasks.md` with 36 tasks across 8 phases.

**Prerequisite check**: All design docs available — research.md, data-model.md, contracts/, quickstart.md, spec.md, plan.md.

**Phase structure**:
- Phase 1 — Setup (T001–T004): Bank_Statements/ dir, .gitignore, .mcp.json odoo entry, .env.example vars
- Phase 2 — Foundational (T005–T007): odoo_mcp.py skeleton with .env loader, auth helper, log helper, FastMCP instance; runtime directories; syntax check
- Phase 3 — US1/P1 MVP (T008–T017): create_customer + create_invoice_draft tools; finance_watcher.py skeleton, CSV parser, dedup state, approval file writer, credit processor, offline queue/retry, main loop, syntax check
- Phase 4 — US2/P2 (T018–T020): post_invoice tool; odoo_invoice_handler.md skill with approve/reject/list/batch operations
- Phase 5 — US3/P3 (T021–T024): get_unpaid_invoices + get_weekly_revenue tools; Dashboard.md Financial Overview template; dashboard update operation in skill
- Phase 6 — US4/P4 (T025–T028): categorize_expense tool; expense keyword classifier; debit processor in finance_watcher.py; odoo_expense_tracker.md skill
- Phase 7 — US5/P5 (T029–T031): match_payment_to_invoice tool; integration into credit processor; odoo_customer_matcher.md skill
- Phase 8 — Polish (T032–T036): syntax checks, gitignore verification, credential audit, connection test, log format verification

**Total tasks**: 36
**Per user story**: US1=10, US2=3, US3=4, US4=4, US5=3, Setup=4, Foundational=3, Polish=5
**Parallel opportunities**: T001–T004 (setup), T008+T009 (US1 tools), T021+T022 (US3 tools), T025+T026 (US4 tools/files), T032+T033+T036 (polish checks)

**Key architectural decisions reflected in tasks**:
- `finance_watcher.py` calls Odoo XML-RPC directly (not via MCP) — same pattern as gmail_watcher.py vs gmail_fastmcp.py
- No automated tests (spec does not request TDD)
- MVP is US1 alone: bank CSV → draft invoice in Odoo + approval file

**MVP scope**: Complete Phases 1–3 (T001–T017) for a demonstrable end-to-end flow.

## Outcome

- Impact: 36 immediately-executable tasks covering all 5 user stories; MVP (US1) isolated to 17 tasks; single-developer sequence defined
- Tests: All tasks validated for format (checkbox + ID + optional P/Story + file path); no format violations
- Files: specs/003-odoo-erp-integration/tasks.md (36 tasks, 8 phases)
- Next prompts: /sp.implement to execute tasks; start with MVP (T001–T017)
- Reflection: finance_watcher.py task sequence is intentionally granular (T010→T016) because each layer builds on the previous — good for incremental verification; odoo_mcp.py tools are added per US phase to align with user story delivery

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results (PASS/FAIL): task format validation PASS x36; user story coverage PASS x5; file path presence PASS
- Prompt variant (if applicable): null
- Next experiment: /sp.implement starting with MVP (Phases 1-3, T001-T017)
