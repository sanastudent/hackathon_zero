# Implementation Plan: Odoo ERP Integration

**Branch**: `003-odoo-erp-integration` | **Date**: 2026-02-25 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `/specs/003-odoo-erp-integration/spec.md`

## Summary

Add Odoo 19 Community ERP as a FastMCP server, a bank statement file watcher, 3 agent skills, and an approval workflow for financial actions — extending the Silver Tier AI Employee with accounting automation. All invoice postings require explicit human approval via the existing `Pending_Approval/` workflow before being committed to Odoo.

## Technical Context

**Language/Version**: Python 3.x (matching existing project — no version constraint specified; stdlib-only additions)
**Primary Dependencies**: `mcp[cli]` with FastMCP (existing), `xmlrpc.client` (Python stdlib — no new pip installs required), `csv` (stdlib), `pathlib` (stdlib), `hashlib` (stdlib), `python-frontmatter` (existing Silver Tier dependency)
**Storage**: File-based (Bank_Statements/ drop zone, Needs_Action/, Pending_Approval/, Done/, Logs/); Odoo PostgreSQL managed internally by Odoo 19
**Testing**: `ast.parse()` syntax checks (existing pattern); manual integration test with Odoo 19 Community running locally; approval workflow tested via file system state inspection
**Target Platform**: Windows 10 (local development), Odoo 19 Community at `localhost:8069`
**Project Type**: Single project — extension of existing `.claude/` flat structure (no new top-level directories for code)
**Performance Goals**: Transaction detection → draft invoice creation ≤ 60 seconds (SC-001); Dashboard update ≤ 5 minutes (SC-003)
**Constraints**: Local-only; CSV-only bank input; single currency (GBP); zero new pip dependencies beyond existing project stack; all credentials in `.env` only
**Scale/Scope**: Small business — ~10–50 bank transactions per day; single user

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Requirement | Status | Evidence |
|-----------|-------------|--------|---------|
| I. Human-in-the-Loop | All financial actions (invoice posting, payment matching) gated through `Pending_Approval/` | **PASS** | FR-004, FR-005, FR-006: all invoice posts require `[AWAITING]_` approval file to be marked APPROVE before `action_post` is called |
| II. MCP-First | Odoo integrated as FastMCP server | **PASS** | `odoo_mcp.py` uses `FastMCP`, registered in `.mcp.json`; no direct API calls outside MCP |
| III. Progressive Autonomy | Silver Tier capabilities preserved | **PASS** | Adds new files only; no modification to existing `gmail_fastmcp.py`, `whatsapp_fastmcp.py`, or existing skills |
| IV. Audit Everything | All operations logged to `Logs/actions.log` | **PASS** | FR-012: all 6 MCP tools log to `Logs/actions.log`; finance_watcher logs every detect/queue/process event |
| V. Fail Safely | Offline queuing and single retry | **PASS** | FR-014: `Needs_Action/queued/` for offline Odoo; one retry then escalate to `Needs_Action/errors/` |

**Constitution Check: ALL GATES PASS** — proceed to implementation.

## Project Structure

### Documentation (this feature)

```text
specs/003-odoo-erp-integration/
├── spec.md            ✅ Feature requirements
├── plan.md            ✅ This file
├── research.md        ✅ Technical decisions (Phase 0)
├── data-model.md      ✅ Entities and relationships (Phase 1)
├── quickstart.md      ✅ Integration scenarios (Phase 1)
├── contracts/
│   └── odoo-mcp-tools.md  ✅ MCP tool contracts (Phase 1)
└── tasks.md           (Phase 2 — /sp.tasks command)
```

### Source Code (repository root extension)

```text
.claude/
├── odoo_mcp.py                          # NEW: FastMCP server (6 Odoo tools)
├── finance_watcher.py                   # NEW: Bank statement CSV watcher
├── skills/
│   ├── odoo_invoice_handler.md          # NEW: Agent skill — transaction → invoice
│   ├── odoo_expense_tracker.md          # NEW: Agent skill — expense categorization
│   └── odoo_customer_matcher.md         # NEW: Agent skill — payment reconciliation
└── utils/
    └── .finance_dedupe.json             # NEW: Transaction dedup state (gitignored)

Bank_Statements/                         # NEW: Drop zone for bank CSV files (gitignored contents)

# Existing directories extended (no structural changes):
Pending_Approval/
  [AWAITING]_invoice_YYYYMMDD_AMOUNT.md  # New file type: financial approvals
Done/
  [POSTED]_invoice_*.md                  # New file type: posted invoices
  [REJECTED]_invoice_*.md                # New file type: rejected financial actions
Needs_Action/
  bank_YYYYMMDD_amount_category.md       # New file type: expense review items
  queued/
    bank_YYYYMMDD_amount.md              # New: offline queue for Odoo-unreachable txns
  errors/
    finance_error_*.md                   # New: failed transaction error reports
Logs/
  actions.log                            # Extended: financial operation entries added

.env                                     # Extended: ODOO_* vars added
.mcp.json                                # Extended: "odoo" server entry added
.gitignore                               # Extended: Bank_Statements/*.csv, .finance_dedupe.json
Dashboard.md                             # Extended: ## Financial Overview section added
```

**Structure Decision**: Single project extension of the existing `.claude/` flat structure. No new top-level source directories — all Python code lives in `.claude/` following the established Silver Tier convention. New vault directories (`Bank_Statements/`, `Needs_Action/queued/`) follow the existing file-based state management pattern.

## Complexity Tracking

No constitution violations. No additional complexity justified.

## Component Design

### Component 1: `odoo_mcp.py` — FastMCP Server

**Pattern**: Identical to `gmail_fastmcp.py` — single file, FastMCP, tools registered with `@mcp.tool()`.

**Initialization**:
```python
# Load .env → read ODOO_URL, ODOO_DB, ODOO_USER, ODOO_PASSWORD
# Authenticate once: uid = common.authenticate(DB, USER, PASSWORD, {})
# Lazy reconnect: re-auth if uid = False (session expired)
mcp = FastMCP("odoo")
```

**Odoo Client Helper** (module-level):
```python
def _odoo_models():
    """Return authenticated (models_proxy, uid) or raise OdooUnreachableError."""
```

**6 Tools** (see contracts/odoo-mcp-tools.md for full contracts):
1. `create_invoice_draft(partner_name, amount, description, email="") -> dict`
2. `get_unpaid_invoices() -> list`
3. `get_weekly_revenue() -> dict`
4. `create_customer(name, email, phone="", address="") -> dict`
5. `categorize_expense(transaction_id, category) -> dict`
6. `match_payment_to_invoice(description, amount, date) -> dict`

**Logging**: Every tool appends to `Logs/actions.log` using `YYYY-MM-DD HH:MM:SS | TOOL | SUMMARY | STATUS [| ID]` format.

**Error Handling**: All tools catch `xmlrpc.client.Fault`, `ConnectionRefusedError`, `socket.timeout` → return `{"error": "odoo_unreachable", "message": ...}` (never raise).

**stdout/stderr Split**: `logging` writes to stderr only; `mcp.run()` owns stdout.

---

### Component 2: `finance_watcher.py` — Bank Statement Watcher

**Trigger**: Run as background process or invoked manually. Polls `Bank_Statements/` every 30 seconds (configurable via `FINANCE_WATCH_INTERVAL` env var).

**Algorithm**:
```
loop:
  1. Retry queued transactions (Needs_Action/queued/) first
  2. Scan Bank_Statements/ for *.csv files
  3. For each CSV not fully processed:
     a. Parse rows with flexible column detection
     b. For each row:
        - Compute dedup_id = sha256(date|amount|description)
        - Skip if dedup_id in .finance_dedupe.json
        - If amount > 0 (credit):
            Try create_invoice_draft via subprocess/MCP call
            On success: create Pending_Approval/[AWAITING]_invoice_*.md
            On odoo_unreachable: write Needs_Action/queued/bank_*.md
        - If amount < 0 (debit):
            Auto-classify category via keyword match
            Try create expense in Odoo (vendor bill draft)
            Create Needs_Action/bank_YYYYMMDD_amount_category.md
        - Log to Logs/actions.log
        - Mark dedup_id as processed in .finance_dedupe.json
  4. Sleep(interval)
```

**CSV Flexible Column Detection**:
- `Date` variants: `date`, `Date`, `DATE`, `Transaction Date`, `Value Date`
- `Amount` variants: `amount`, `Amount`, `AMOUNT`, `Debit`, `Credit`, `Value`
- `Description` variants: `description`, `Description`, `Narrative`, `Details`, `Reference`

**Expense Category Keyword Matching** (9 categories, see research.md):
```python
_EXPENSE_CATEGORIES = {
    "Software & Subscriptions": ["software", "saas", "subscription", "license", "hosting"],
    "Office Supplies": ["office", "supplies", "stationery", "printer"],
    "Travel & Transport": ["uber", "taxi", "transport", "flight", "hotel", "travel", "train"],
    "Food & Entertainment": ["restaurant", "cafe", "food", "lunch", "dinner", "coffee"],
    "Utilities": ["electric", "gas", "water", "internet", "phone", "broadband"],
    "Marketing & Advertising": ["ads", "advertising", "marketing", "campaign"],
    "Professional Services": ["lawyer", "accountant", "consultant", "legal", "advisor"],
    "Equipment & Hardware": ["equipment", "hardware", "computer", "laptop", "monitor"],
}
# Default: "Uncategorized"
```

**Approval File Format** for invoice creation:
```markdown
# Invoice Approval Request

## Approval Metadata
- **Status**: AWAITING
- **Type**: odoo_invoice
- **Action**: post_invoice
- **Submitted**: YYYY-MM-DD HH:MM:SS
- **Odoo Invoice ID**: [draft invoice ID from create_invoice_draft response]
- **Transaction ID**: [dedup hash]
- **Submitted by**: finance_watcher

## Invoice Details
- **Partner**: [partner_name]
- **Amount**: £[amount]
- **Description**: [bank transaction description]
- **Bank Transaction Date**: YYYY-MM-DD
- **Source File**: Bank_Statements/[filename].csv

## Decision
- [ ] **APPROVE** — odoo_invoice_handler skill will post invoice and move to Done/[POSTED]_
- [ ] **REJECT** — invoice stays in draft, file moves to Done/[REJECTED]_
```

---

### Component 3: Agent Skills (3 new markdown files)

#### `odoo_invoice_handler.md`

**Purpose**: Process finance watcher outputs — route approved invoices to Odoo, handle rejected ones.

**Triggers**:
- User: "approve invoice [filename]" or "approve all pending invoices"
- User: "reject invoice [filename]"
- User: "post invoice to Odoo"

**Operations**:
1. **Approve**: Mark APPROVE checkbox → call `create_invoice_draft` (already done) + call Odoo `action_post` → move file to `Done/[POSTED]_*.md` → log
2. **Reject**: Mark REJECT checkbox → move file to `Done/[REJECTED]_*.md` → invoice stays draft in Odoo → log
3. **List pending**: Show all `[AWAITING]_invoice_*` files with amounts and partners
4. **Check payment match**: Call `match_payment_to_invoice` for incoming payments

---

#### `odoo_expense_tracker.md`

**Purpose**: Review and reclassify auto-categorized expenses.

**Triggers**:
- User: "show recent expenses"
- User: "recategorize [expense] as [category]"
- User: "what's in Needs_Action for expenses?"

**Operations**:
1. **List expenses**: Show all `bank_*_category.md` files in `Needs_Action/`
2. **Recategorize**: Call `categorize_expense(transaction_id, new_category)` → update file → log
3. **Confirm**: Mark expense as reviewed; move to `Done/[REVIEWED]_expense_*.md`

---

#### `odoo_customer_matcher.md`

**Purpose**: Match incoming payments to customers and open invoices.

**Triggers**:
- User: "match payments to invoices"
- User: "who paid [amount] on [date]?"
- User: "create customer [name]"

**Operations**:
1. **Match payment**: Call `match_payment_to_invoice(description, amount, date)` → show result with confidence level
2. **Create customer**: Call `create_customer(name, email, phone, address)` → confirm creation
3. **Show unmatched**: List `[AWAITING]_invoice_*` files where match_confidence is "unmatched"

---

### Component 4: Dashboard Extension

**File modified**: `Dashboard.md`
**Section added**: `## Financial Overview` (regenerated on demand by `odoo_invoice_handler.md` skill)

**Update process**:
1. Skill calls `get_unpaid_invoices()` and `get_weekly_revenue()`
2. Reads last 5 entries from `Logs/actions.log` tagged with `CREATE_INVOICE_DRAFT` or `POST_INVOICE`
3. Rewrites the `## Financial Overview` section in-place

---

### Component 5: Configuration Updates

**`.env` additions**:
```
ODOO_URL=http://localhost:8069
ODOO_DB=odoo
ODOO_USER=admin
ODOO_PASSWORD=
```

**`.mcp.json` addition**:
```json
"odoo": {
  "command": "python",
  "args": [".claude/odoo_mcp.py"],
  "env": {
    "PYTHONUNBUFFERED": "1"
  }
}
```

**`.gitignore` additions**:
```
Bank_Statements/*.csv
.claude/utils/.finance_dedupe.json
```

## Implementation Phases (for /sp.tasks)

### Phase 0: Setup & Configuration
- Add `.env.example` entries for Odoo vars
- Create `Bank_Statements/` directory with `.gitkeep`
- Add `Bank_Statements/*.csv` and `.finance_dedupe.json` to `.gitignore`
- Update `.mcp.json` with `odoo` server entry

### Phase 1: Odoo MCP Server (Core)
- Implement `odoo_mcp.py` with Odoo XML-RPC client helper
- Implement `create_invoice_draft` tool
- Implement `get_unpaid_invoices` tool
- Implement `get_weekly_revenue` tool
- Implement `create_customer` tool
- Implement `categorize_expense` tool
- Implement `match_payment_to_invoice` tool
- Syntax check: `python -c "import ast; ast.parse(open('.claude/odoo_mcp.py').read())"`

### Phase 2: Finance Watcher
- Implement `finance_watcher.py` with polling loop and CSV parser
- Implement flexible column detection
- Implement expense keyword categorization
- Implement dedup state management (`.finance_dedupe.json`)
- Implement approval file creation for credits
- Implement expense review file creation for debits
- Implement offline queuing to `Needs_Action/queued/`
- Implement retry-on-startup for queued transactions
- Syntax check: `python -c "import ast; ast.parse(open('.claude/finance_watcher.py').read())"`

### Phase 3: Agent Skills
- Write `odoo_invoice_handler.md`
- Write `odoo_expense_tracker.md`
- Write `odoo_customer_matcher.md`

### Phase 4: Integration & Dashboard
- Add `## Financial Overview` section template to `Dashboard.md`
- Verify Odoo MCP server registers correctly in Claude Code
- Integration test: CSV → draft invoice → approval file (with Odoo running)
- Integration test: approval → posted invoice → Done/ file
- Integration test: Odoo offline → queued file → retry
- Integration test: get_weekly_revenue() returns correct data

### Phase 5: Final Checks
- Verify `.gitignore` covers all sensitive/runtime files
- Verify no credentials in committed files
- Verify all operations produce `Logs/actions.log` entries
- Syntax check all new Python files
- Update `Dashboard.md` with initial financial section

## Risk Analysis

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Odoo not installed or version mismatch | Medium | High | Provide clear setup docs in quickstart.md; test with demo Odoo DB |
| CSV column names don't match any variant | Low | Medium | Flexible column detection + `Uncategorized` fallback; user can rename CSV columns |
| Duplicate invoices if dedup file corrupted | Low | High | Dedup key is deterministic (hash of date+amount+description); even without dedup file, same hash = same key = idempotent Odoo create |
| Partner name not found in Odoo | Low | Low | `create_invoice_draft` creates new partner automatically |
| `.mcp.json` odoo server fails to start | Low | High | Python odoo_mcp.py fails gracefully; other MCP servers unaffected (constitution Principle V) |

## ADR Suggestions

📋 **Architectural decision detected**: Using `xmlrpc.client` (stdlib) vs third-party Odoo client library — Document reasoning? Run `/sp.adr odoo-client-library-choice`

📋 **Architectural decision detected**: File-based approval workflow for financial actions vs in-app approval UI — Document reasoning? Run `/sp.adr financial-approval-mechanism`
