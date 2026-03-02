# Tasks: Odoo ERP Integration

**Input**: Design documents from `/specs/003-odoo-erp-integration/`
**Prerequisites**: plan.md ✅, spec.md ✅, research.md ✅, data-model.md ✅, contracts/ ✅, quickstart.md ✅

**Tests**: No automated test tasks — spec does not request TDD. Manual integration verification tasks included as implementation checkpoints.

**Organization**: Tasks grouped by user story. No tests needed before implementation per project conventions.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no shared state dependencies)
- **[Story]**: User story this task belongs to (US1–US5 from spec.md)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Directory structure, configuration, and gitignore — required before any code is written.

- [X] T001 Create `Bank_Statements/` directory at project root with a `.gitkeep` placeholder file
- [X] T002 Update `.gitignore` to exclude `Bank_Statements/*.csv` and `.claude/utils/.finance_dedupe.json`
- [X] T003 Add `"odoo"` server entry to `.mcp.json` — `command: "python"`, `args: [".claude/odoo_mcp.py"]`, `env: {PYTHONUNBUFFERED: "1"}`
- [X] T004 [P] Add Odoo environment variables to `.env.example` — `ODOO_URL=http://localhost:8069`, `ODOO_DB=odoo`, `ODOO_USER=admin`, `ODOO_PASSWORD=` with inline comments

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core Odoo MCP server skeleton and runtime directories that ALL user stories depend on. Must complete before any user story phase begins.

**⚠️ CRITICAL**: No user story implementation can begin until this phase is complete.

- [X] T005 Create `.claude/odoo_mcp.py` with: `.env` loader (identical pattern to `gmail_fastmcp.py` lines 36–48), credentials as module-level globals (`ODOO_URL`, `ODOO_DB`, `ODOO_USER`, `ODOO_PASSWORD`), stderr-only logging setup, `_LOG_FILE` constant pointing to `Logs/actions.log` at project root, `_log_action(tool, summary, status, odoo_id=None)` helper writing `YYYY-MM-DD HH:MM:SS | TOOL | SUMMARY | STATUS [| ID]` format, `_odoo_authenticate()` function returning `(models_proxy, uid)` using `xmlrpc.client.ServerProxy` — re-authenticates on each call to handle session expiry, catches `ConnectionRefusedError`/`socket.gaierror`/`xmlrpc.client.Fault` and raises a local `OdooUnreachableError`, and finally `mcp = FastMCP("odoo")` instance with `if __name__ == "__main__": mcp.run()`
- [X] T006 Create `Needs_Action/queued/` and `Needs_Action/errors/` directories at project root with `.gitkeep` placeholder files
- [X] T007 Verify `.claude/odoo_mcp.py` syntax: `python -c "import ast; ast.parse(open('.claude/odoo_mcp.py').read()); print('PASS')"`

**Checkpoint**: Odoo MCP server skeleton importable and syntax-valid. Runtime directories exist. User story phases can now begin.

---

## Phase 3: User Story 1 — Bank Transaction to Draft Invoice (Priority: P1) 🎯 MVP

**Goal**: Drop a bank statement CSV into `Bank_Statements/`, get a draft invoice in Odoo and an `[AWAITING]_invoice_*.md` approval file in `Pending_Approval/` within 60 seconds. Duplicates are prevented.

**Independent Test**: Drop `Bank_Statements/test_statement.csv` with one credit row (positive amount). Verify: (1) Odoo draft invoice created with correct partner/amount, (2) `Pending_Approval/[AWAITING]_invoice_*.md` file exists with correct metadata, (3) Running watcher again with same CSV creates no duplicate invoice or approval file.

### Implementation

- [X] T008 [P] [US1] Add `create_customer(name: str, email: str, phone: str = "", address: str = "") -> dict` tool to `.claude/odoo_mcp.py` — search `res.partner` with domain `[('name', 'ilike', name.strip()), ('is_company', '=', True)]`, if found return `{"partner_id": id, "name": name, "created": False}`, else create with `is_company=True` and return `{"partner_id": id, "name": name, "created": True}`; call `_log_action("CREATE_CUSTOMER", ...)` and catch `OdooUnreachableError` returning `{"error": "odoo_unreachable", "message": ...}`
- [X] T009 [P] [US1] Add `create_invoice_draft(partner_name: str, amount: float, description: str, email: str = "") -> dict` tool to `.claude/odoo_mcp.py` — validate `amount > 0` and `partner_name` not empty (return `{"error": "validation_error", ...}` if not), call `create_customer` to get `partner_id`, create `account.move` record with `move_type="out_invoice"`, `partner_id=partner_id`, `invoice_line_ids=[(0, 0, {"name": description, "quantity": 1, "price_unit": amount})]`; return `{"invoice_id": id, "invoice_name": name, "state": "draft", "partner_id": pid, "partner_name": partner_name, "amount": amount}`; call `_log_action("CREATE_INVOICE_DRAFT", ...)` with Odoo ID; catch `OdooUnreachableError`
- [X] T010 [US1] Create `.claude/finance_watcher.py` skeleton — `.env` loader pattern (identical to `gmail_fastmcp.py`), credential globals (`ODOO_URL`, `ODOO_DB`, `ODOO_USER`, `ODOO_PASSWORD`), `FINANCE_WATCH_INTERVAL = int(os.environ.get("FINANCE_WATCH_INTERVAL", "30"))`, path constants: `_SCRIPT_DIR = Path(__file__).parent`, `PROJECT_ROOT = _SCRIPT_DIR.parent`, `BANK_STATEMENTS_DIR`, `NEEDS_ACTION_DIR`, `PENDING_APPROVAL_DIR`, `DONE_DIR`, `QUEUED_DIR`, `ERRORS_DIR`, `LOG_FILE`, stderr logging setup, `_odoo_authenticate()` function identical to `odoo_mcp.py` (call Odoo `common.authenticate`, return `(models, uid)`, raise `OdooUnreachableError` on failure), `_log_action(action, summary, status, odoo_id=None)` appending to `Logs/actions.log`
- [X] T011 [US1] Add CSV flexible column detection and parser to `.claude/finance_watcher.py` — `_detect_columns(header_row: list) -> dict` maps "date", "amount", "description" to actual column indices, checking these variants: Date (`date`, `Date`, `DATE`, `Transaction Date`, `Value Date`), Amount (`amount`, `Amount`, `AMOUNT`, `Debit`, `Credit`, `Value`), Description (`description`, `Description`, `Narrative`, `Details`, `Reference`); raises `ValueError` if no date or amount column found; `parse_csv(csv_path: Path) -> list[dict]` opens CSV with `csv.DictReader`, calls `_detect_columns`, iterates rows, converts amount to float, skips zero-amount rows, classifies `direction="credit"` if amount > 0 else `"debit"`, returns list of `{date, amount, description, direction}` dicts
- [X] T012 [US1] Add SHA-256 dedup state manager to `.claude/finance_watcher.py` — `_dedup_key(date, amount, description) -> str` computes `hashlib.sha256(f"{date}|{amount:.2f}|{description}".encode()).hexdigest()`; `DedupeStore` class: `__init__(path)` loads JSON from path silently on missing/corrupt file (starts with `{}`), `is_processed(key) -> bool`, `mark_processed(key)` adds key with ISO timestamp value and saves JSON immediately
- [X] T013 [US1] Add approval file writer to `.claude/finance_watcher.py` — `write_invoice_approval_file(partner_name, amount, description, date, source_file, invoice_id, transaction_id)` creates `Pending_Approval/[AWAITING]_invoice_YYYYMMDD_{amount:.2f}.md` using the markdown format from plan.md Component 2 section (with ## Approval Metadata, ## Invoice Details, ## Decision checkboxes)
- [X] T014 [US1] Add credit transaction processor to `.claude/finance_watcher.py` — `process_credit(row: dict, source_file: str, dedup: DedupeStore)`: compute `tx_id = _dedup_key(...)`, return early if `dedup.is_processed(tx_id)`, call `_odoo_authenticate()`, call `xmlrpc` to find-or-create partner then create invoice draft (same logic as `create_invoice_draft` MCP tool), on success call `write_invoice_approval_file(...)` + `dedup.mark_processed(tx_id)` + `_log_action("DETECT_CREDIT", ...)`, on `OdooUnreachableError` call `write_queued_file(row, source_file)` + `_log_action("QUEUE", ..., "ODOO_OFFLINE")`
- [X] T015 [US1] Add offline queue writer and retry processor to `.claude/finance_watcher.py` — `write_queued_file(row, source_file)` writes `Needs_Action/queued/bank_{date}_{amount:.2f}.md` with raw row data and `queued_at` timestamp; `retry_queued(dedup: DedupeStore)` scans `QUEUED_DIR/*.md`, parses each queued file's fields, calls `process_credit(row, source_file, dedup)`, on success deletes queued file, on second `OdooUnreachableError` leaves file in place (one retry total, no escalation until next cycle)
- [X] T016 [US1] Add main polling loop to `.claude/finance_watcher.py` — `main()` function: create `DedupeStore`, call `retry_queued(dedup)`, scan `BANK_STATEMENTS_DIR/*.csv` with `glob`, for each CSV call `parse_csv(csv_path)` then for each row call `process_credit(row, csv_path.name, dedup)` if `direction=="credit"` else `process_debit(row, csv_path.name, dedup)` (stub for now — returns without action if process_debit not yet implemented), log cycle completion, `time.sleep(FINANCE_WATCH_INTERVAL)`; `if __name__ == "__main__": main()`
- [X] T017 [US1] Verify `.claude/finance_watcher.py` syntax: `python -c "import ast; ast.parse(open('.claude/finance_watcher.py').read()); print('PASS')"`

**Checkpoint**: US1 complete — drop a credit CSV and verify draft invoice + approval file created. Duplicate run creates no new files.

---

## Phase 4: User Story 2 — Human Approval Gates Financial Posting (Priority: P2)

**Goal**: Mark an approval file as APPROVED, the invoice posts in Odoo and moves to `Done/[POSTED]_*`. Mark REJECTED, invoice stays draft and moves to `Done/[REJECTED]_*`. No posting without explicit approval.

**Independent Test**: With a draft invoice existing in Odoo and its `[AWAITING]_invoice_*.md` in `Pending_Approval/`, ask Claude "approve invoice [filename]". Verify: (1) Odoo invoice state changes to "posted", (2) file moves to `Done/[POSTED]_*.md`, (3) `Logs/actions.log` contains POST_INVOICE entry. Repeat with "reject" — invoice stays draft, file moves to `Done/[REJECTED]_*.md`.

### Implementation

- [X] T018 [US2] Add `post_invoice(invoice_id: int) -> dict` tool to `.claude/odoo_mcp.py` — call `models.execute_kw(DB, uid, PASSWORD, "account.move", "action_post", [[invoice_id]])`, return `{"invoice_id": invoice_id, "state": "posted", "status": "ok"}`; catch `OdooUnreachableError` and `xmlrpc.client.Fault` (e.g., already posted) returning `{"error": "...", "message": ...}`; call `_log_action("POST_INVOICE", f"invoice_id={invoice_id}", "POSTED", invoice_id)`
- [X] T019 [US2] Create `.claude/skills/odoo_invoice_handler.md` — full agent skill markdown with: PURPOSE (manage financial approval workflow), INPUT (Pending_Approval/ AWAITING files, user commands), OUTPUT (Done/[POSTED]_* and Done/[REJECTED]_* files, Odoo state changes, Logs/actions.log entries), and these OPERATIONS: **List Pending Invoices** (scan Pending_Approval/ for [AWAITING]_invoice_* files, display partner/amount/submitted date table), **Approve Invoice** (find AWAITING file by name/partial match → change prefix to [APPROVED]_ → call `post_invoice(odoo_invoice_id)` MCP tool → move file to Done/[POSTED]_*.md → log `APPROVE | filename | POSTED`), **Reject Invoice** (change prefix to [REJECTED]_ → do NOT call post_invoice → move file to Done/[REJECTED]_*.md → log `REJECT | filename | REJECTED`), **Batch Approve** (list all AWAITING invoice files, confirm with user, process sequentially), with STATE MACHINE diagram showing Pending_Approval/[AWAITING] → approved → Done/[POSTED] or → rejected → Done/[REJECTED], and EXAMPLES section
- [X] T020 [US2] Verify `post_invoice` tool contract vs plan: confirm `.claude/odoo_mcp.py` `post_invoice` logs in correct format and `odoo_invoice_handler.md` references correct file name patterns (`[AWAITING]_invoice_*`, `[POSTED]_*`, `[REJECTED]_*`)

**Checkpoint**: US2 complete — approval workflow fully operational. No financial record posts without human sign-off.

---

## Phase 5: User Story 3 — Financial Dashboard at a Glance (Priority: P3)

**Goal**: After asking Claude to update the dashboard, `Dashboard.md` shows accurate unpaid invoice count, weekly revenue, last 5 transactions, and Odoo connection status.

**Independent Test**: With at least one posted invoice in Odoo, ask Claude "update the financial dashboard". Verify `Dashboard.md` contains `## Financial Overview` section with correct unpaid count, non-zero (or zero) weekly revenue figure, and connection status "Connected".

### Implementation

- [X] T021 [P] [US3] Add `get_unpaid_invoices() -> list` tool to `.claude/odoo_mcp.py` — search `account.move` with domain `[('move_type', '=', 'out_invoice'), ('payment_state', '!=', 'paid'), ('state', '=', 'posted')]`, fetch fields `['id', 'name', 'partner_id', 'amount_total', 'invoice_date', 'invoice_date_due']`, compute `days_overdue = max(0, (today - invoice_date_due).days)` for each, return list of `{"id", "name", "partner", "amount_due", "invoice_date", "days_overdue"}`; on `OdooUnreachableError` return `{"error": "odoo_unreachable", "message": ...}`; call `_log_action("GET_UNPAID_INVOICES", ...)`
- [X] T022 [P] [US3] Add `get_weekly_revenue() -> dict` tool to `.claude/odoo_mcp.py` — compute `week_start` as most recent Monday (`today - timedelta(days=today.weekday())`), `week_end = week_start + timedelta(days=6)`, search `account.move` with domain `[('move_type', '=', 'out_invoice'), ('payment_state', '=', 'paid'), ('invoice_date', '>=', str(week_start)), ('invoice_date', '<=', str(week_end))]`, sum `amount_total`, return `{"week_start": str, "week_end": str, "total": float, "invoice_count": int, "currency": "GBP"}`; on `OdooUnreachableError` return `{"error": "odoo_unreachable", ...}`; call `_log_action("GET_WEEKLY_REVENUE", ...)`
- [X] T023 [US3] Add `## Financial Overview` section template to `Dashboard.md` — insert after existing last section: `## Financial Overview\n*Last updated: never — run odoo_invoice_handler skill to refresh*\n\n| Metric | Value |\n|--------|-------|\n| Unpaid Invoices | — |\n| Weekly Revenue | — |\n| Odoo Status | — |\n\n### Recent Transactions (Last 5)\n| Date | Amount | Partner | Status |\n|------|--------|---------|--------|\n| — | — | — | — |`
- [X] T024 [US3] Add **Update Dashboard** operation to `.claude/skills/odoo_invoice_handler.md` — trigger: user says "update financial dashboard" or "refresh dashboard"; instructions: (1) call `get_unpaid_invoices()` — if error set status "Offline", else compute count and sum; (2) call `get_weekly_revenue()` — use total; (3) read last 5 lines from `Logs/actions.log` matching `CREATE_INVOICE_DRAFT|POST_INVOICE` pattern to build recent transactions list; (4) rewrite the `## Financial Overview` section in `Dashboard.md` with current timestamp, table values, and recent transactions table; (5) confirm "Dashboard updated"

**Checkpoint**: US3 complete — dashboard reflects live Odoo data on demand.

---

## Phase 6: User Story 4 — Expense Categorization (Priority: P4)

**Goal**: A debit CSV row is classified into one of 9 business categories, a vendor bill draft is created in Odoo, and a `bank_YYYYMMDD_amount_category.md` review file appears in `Needs_Action/`.

**Independent Test**: Drop a CSV with one debit row (negative amount) with description "Notion subscription". Verify: (1) `Needs_Action/bank_YYYYMMDD_-25.00_Software_Subscriptions.md` created, (2) Odoo contains a vendor bill draft for that amount, (3) `Logs/actions.log` has DETECT_DEBIT entry.

### Implementation

- [X] T025 [P] [US4] Add `categorize_expense(transaction_id: str, category: str) -> dict` tool to `.claude/odoo_mcp.py` — validate `category` is in the valid 9-category list (return `{"error": "invalid_category", ...}` if not), search `account.move` with domain `[('move_type', '=', 'in_invoice'), ('narration', 'ilike', transaction_id)]`, if not found return `{"error": "transaction_not_found", ...}`, else update the first `invoice_line_ids` name to `category`, return `{"expense_id": id, "category": category, "status": "categorized"}`; call `_log_action("CATEGORIZE_EXPENSE", ...)`
- [X] T026 [US4] Add expense keyword category classifier to `.claude/finance_watcher.py` — `_EXPENSE_CATEGORIES` dict with 8 keyword-mapped categories + default "Uncategorized" (from plan.md Component 2), `classify_expense(description: str) -> str` iterates categories, returns first match or "Uncategorized"; safe file-system name helper `_safe_category_name(cat: str) -> str` replaces spaces/& with underscores for filename use
- [X] T027 [US4] Add debit transaction processor to `.claude/finance_watcher.py` — `process_debit(row: dict, source_file: str, dedup: DedupeStore)`: compute `tx_id = _dedup_key(...)`, return early if processed, classify category via `classify_expense(row["description"])`, call `_odoo_authenticate()`, create `account.move` vendor bill draft (`move_type="in_invoice"`) with `narration=tx_id` for traceability, create `Needs_Action/bank_{date}_{abs(amount):.2f}_{safe_category}.md` with fields: Status REVIEW, Type expense, Category, Amount, Date, Description, Source File, Odoo Expense ID; `dedup.mark_processed(tx_id)`, `_log_action("DETECT_DEBIT", ...)`; on `OdooUnreachableError` write to `QUEUED_DIR` and log `ODOO_OFFLINE`
- [X] T028 [US4] Create `.claude/skills/odoo_expense_tracker.md` — agent skill with: PURPOSE (review and reclassify auto-categorized expenses), OPERATIONS: **List Recent Expenses** (scan Needs_Action/ for bank_*_category.md files, display category/amount/vendor table), **Recategorize Expense** (user says "recategorize [file] as [category]" → call `categorize_expense(transaction_id, new_category)` MCP tool → update Needs_Action file category field → log), **Confirm Expense Reviewed** (move file from Needs_Action/ to Done/[REVIEWED]_expense_*.md → log), VALID CATEGORIES list (the 9 categories), EXAMPLES section

**Checkpoint**: US4 complete — outgoing transactions classified and in Odoo as vendor bills.

---

## Phase 7: User Story 5 — Payment-to-Invoice Matching (Priority: P5)

**Goal**: When an incoming payment is detected, the system attempts to match it to an existing open invoice. The approval file includes match confidence. Manual reconciliation is reduced.

**Independent Test**: Create an open posted invoice for "Acme Corp £500" in Odoo. Drop a CSV with credit £500 and description "Payment Acme Corp". Verify the approval file contains `match_confidence: exact` and `invoice_id` pointing to the correct Odoo invoice.

### Implementation

- [X] T029 [US5] Add `match_payment_to_invoice(description: str, amount: float, date: str) -> dict` tool to `.claude/odoo_mcp.py` — fetch all open posted unpaid invoices (`move_type=out_invoice, state=posted, payment_state!=paid`); for each invoice check if `partner_name.lower()` is a substring of `description.lower()`; if partner found AND `abs(invoice.amount_total - amount) < 0.01` → `match_confidence="exact"`; if partner found but amount differs → `match_confidence="partial"`; no partner found → `match_confidence="unmatched"`; return best match as `{"invoice_id": id|None, "invoice_name": str|None, "match_confidence": str, "partner": str|None, "invoice_amount": float|None}`; call `_log_action("MATCH_PAYMENT", ...)`
- [X] T030 [US5] Integrate payment matching into `.claude/finance_watcher.py` credit processor — in `process_credit()`, before calling Odoo to create invoice, first call `match_payment_to_invoice(description, abs(amount), date)` via xmlrpc (same auth context); store `match_confidence` and `matched_invoice_id`; add to approval file metadata: `- **Match Confidence**: {match_confidence}` and `- **Matched Invoice ID**: {matched_invoice_id or "None"}`; if `match_confidence == "exact"` note in approval file "This payment likely settles invoice {invoice_name}"
- [X] T031 [US5] Create `.claude/skills/odoo_customer_matcher.md` — agent skill with: PURPOSE (match incoming payments to customers and open invoices), OPERATIONS: **Match Payment** (user says "match payment [amount] from [description]" → call `match_payment_to_invoice` MCP tool → display result with confidence level and matched invoice details), **Create Customer** (user says "create customer [name]" → call `create_customer` MCP tool → confirm created or existing partner ID), **Show Unmatched Payments** (scan Pending_Approval/[AWAITING]_invoice_* files, display those with `Match Confidence: unmatched` or `partial`), EXAMPLES section showing exact/partial/unmatched scenarios

**Checkpoint**: US5 complete — all 5 user stories independently functional.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Verification, security hardening, and final integration validation across all stories.

- [X] T032 [P] Final syntax check all new Python files: `python -c "import ast; [ast.parse(open(f).read()) for f in ['.claude/odoo_mcp.py', '.claude/finance_watcher.py']]; print('All PASS')"`
- [X] T033 [P] Verify `.gitignore` exclusions: `git check-ignore -v Bank_Statements/.gitkeep`, `git check-ignore -v .claude/utils/.finance_dedupe.json` — confirm only the CSV contents are ignored (not the `.gitkeep`)
- [X] T034 Verify no credentials in committed files: confirm `.env` is in `.gitignore`, confirm `.env.example` contains only placeholder values (empty `ODOO_PASSWORD=`), confirm no `ODOO_PASSWORD` values appear in any `.py` or `.md` file
- [X] T035 Run quickstart.md Scenario 1 (Odoo connection test): if Odoo is running locally, ask Claude "how many unpaid invoices do we have?" and verify `Logs/actions.log` contains `GET_UNPAID_INVOICES` entry; if Odoo is not available, verify graceful `{"error": "odoo_unreachable"}` response without crash
- [X] T036 [P] Verify audit log format: review `Logs/actions.log` entries produced during development/testing confirm format `YYYY-MM-DD HH:MM:SS | TOOL | SUMMARY | STATUS [| ID]` — no credentials, no stack traces, no PII in log entries

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Phase 1 completion — **BLOCKS all user stories**
- **US1 (Phase 3)**: Depends on Phase 2 — can start after T007 passes
- **US2 (Phase 4)**: Depends on Phase 3 completion (needs draft invoices to exist for posting)
- **US3 (Phase 5)**: Depends on Phase 2 — can run in parallel with US2 (different files)
- **US4 (Phase 6)**: Depends on Phase 3 completion (reuses finance_watcher.py foundation)
- **US5 (Phase 7)**: Depends on Phase 3 completion (extends credit processor); benefits from US2 having open invoices to match against
- **Polish (Phase 8)**: Depends on all desired user stories complete

### User Story Dependencies (within US phases)

- **US1**: `odoo_mcp.py` skeleton (T005) → `create_customer` + `create_invoice_draft` tools (T008, T009) → `finance_watcher.py` skeleton (T010) → CSV parser (T011) → dedup (T012) → approval writer (T013) → credit processor (T014) → queue (T015) → main loop (T016) → syntax check (T017)
- **US2**: US1 complete → `post_invoice` tool (T018) → `odoo_invoice_handler.md` skill (T019) → verification (T020)
- **US3**: Phase 2 complete → `get_unpaid_invoices` (T021) + `get_weekly_revenue` (T022) in parallel → Dashboard template (T023) → dashboard update in skill (T024)
- **US4**: US1 `finance_watcher.py` exists → `categorize_expense` tool (T025) + classifier (T026) in parallel → debit processor (T027) → `odoo_expense_tracker.md` skill (T028)
- **US5**: US1 credit processor exists → `match_payment_to_invoice` tool (T029) → integrate into credit processor (T030) → `odoo_customer_matcher.md` skill (T031)

### Parallel Opportunities

Within Phase 1: T001–T004 all parallelizable (different files)
Within Phase 2: T005–T007 must be sequential (T007 validates T005)
Within Phase 3 (US1): T008 + T009 parallelizable (same file, different functions — if editing tool supports; else sequential)
Within Phase 5 (US3): T021 + T022 parallelizable (different tool functions in same file)
Within Phase 6 (US4): T025 + T026 parallelizable (different files: odoo_mcp.py vs finance_watcher.py)
US3 + US2: can proceed in parallel after Phase 2 (different files)

---

## Parallel Example: US1 Tools (Phase 3 start)

```bash
# T008 and T009 both add to odoo_mcp.py — run sequentially or in separate editing passes:
Task: "Add create_customer tool to .claude/odoo_mcp.py"
Task: "Add create_invoice_draft tool to .claude/odoo_mcp.py (after T008 complete)"

# T010–T016 are sequential — each builds on the previous in finance_watcher.py
```

## Parallel Example: US3 Tools (Phase 5)

```bash
# T021 and T022 both add to odoo_mcp.py — run sequentially:
Task: "Add get_unpaid_invoices tool to .claude/odoo_mcp.py"
Task: "Add get_weekly_revenue tool to .claude/odoo_mcp.py"

# T023 modifies Dashboard.md — can run in parallel with T021/T022:
Task: "Add Financial Overview section template to Dashboard.md"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001–T004)
2. Complete Phase 2: Foundational (T005–T007) — CRITICAL
3. Complete Phase 3: User Story 1 (T008–T017)
4. **STOP and VALIDATE**: Drop test CSV, verify draft invoice in Odoo and approval file in `Pending_Approval/`
5. Demo: bank transaction → reviewable draft invoice in under 60 seconds

### Incremental Delivery

1. Setup + Foundational → skeleton ready
2. US1 → bank-to-invoice detection working → **MVP**
3. US2 → approval gating working → **Constitution compliant**
4. US3 → dashboard live → visibility added
5. US4 → expense tracking added → expense categorization working
6. US5 → payment matching added → reconciliation supported
7. Polish → security verified, logs validated → **Gold Tier complete**

### Single-Developer Sequence

```
T001 → T002 → T003 → T004 → T005 → T006 → T007
→ T008 → T009 → T010 → T011 → T012 → T013 → T014 → T015 → T016 → T017  [US1 MVP]
→ T018 → T019 → T020  [US2]
→ T021 → T022 → T023 → T024  [US3]
→ T025 → T026 → T027 → T028  [US4]
→ T029 → T030 → T031  [US5]
→ T032 → T033 → T034 → T035 → T036  [Polish]
```

---

## Notes

- `[P]` tasks = different files or independent functions, no shared state dependencies
- `[Story]` label maps task to user story for traceability
- No automated tests required — spec does not request TDD; manual verification via quickstart.md scenarios
- `finance_watcher.py` calls Odoo XML-RPC directly (not via MCP protocol) — same pattern as `gmail_watcher.py` vs `gmail_fastmcp.py`
- All new code lives in `.claude/` — no new top-level directories for source code
- Commit after each user story phase completes (each phase is independently testable)
- Constitution check: verify Human-in-the-Loop (T019), Audit Everything (T035/T036), Fail Safely (T015) after each story
