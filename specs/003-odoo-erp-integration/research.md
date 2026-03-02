# Research: Odoo ERP Integration

**Phase**: 0 — Outline & Research
**Feature**: 003-odoo-erp-integration
**Date**: 2026-02-25

## Technical Unknowns Resolved

### 1. Odoo 19 Community JSON-RPC Interface

**Decision**: Use Python's built-in `xmlrpc.client` (stdlib) via the `object` endpoint for all CRUD operations; use the `common` endpoint for authentication.

**Rationale**: Odoo's XML-RPC interface is stable, well-documented, and requires zero third-party dependencies. The `xmlrpc.client` module is part of Python stdlib — no `pip install` required beyond the existing project stack.

**Alternatives Considered**:
- `odoorpc` (third-party library): Cleaner API but adds an external dependency; rejected to keep the dependency footprint minimal.
- `jsonrpc2` over HTTP: Odoo supports JSON-RPC at `/web/dataset/call_kw` but it requires session cookie management and is less stable across Odoo versions than XML-RPC.
- OCA `python-odoo-client`: Heavyweight, not needed for our 6-tool surface.

**Odoo XML-RPC Pattern**:
```python
import xmlrpc.client

uid = xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/common").authenticate(
    ODOO_DB, ODOO_USER, ODOO_PASSWORD, {}
)
models = xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/object")
# Create invoice: models.execute_kw(ODOO_DB, uid, ODOO_PASSWORD, 'account.move', 'create', [values])
# Read: models.execute_kw(ODOO_DB, uid, ODOO_PASSWORD, 'account.move', 'search_read', [[domain]], {fields, limit})
```

**Odoo Model Mapping**:
- Invoice: `account.move` (move_type = `out_invoice`, state = `draft` → `posted`)
- Customer/Partner: `res.partner`
- Expense: `account.move` (move_type = `in_invoice`) or `hr.expense` (if HR Expense module installed; default to `account.move` as it requires no extra modules)
- Payment: `account.payment`

**Key Fields for Invoice Creation**:
```python
{
    'move_type': 'out_invoice',
    'partner_id': partner_id,
    'invoice_line_ids': [(0, 0, {
        'name': description,
        'quantity': 1,
        'price_unit': amount,
    })],
}
```

### 2. FastMCP Server Pattern

**Decision**: Follow the exact pattern from `gmail_fastmcp.py` — single file, `FastMCP` instance, tools registered with `@mcp.tool()`, run with `mcp.run()`.

**Rationale**: The existing codebase has two working FastMCP servers (Gmail, WhatsApp). Reusing the identical pattern ensures consistency, predictable registration in `.mcp.json`, and zero learning curve.

**Key Pattern Confirmed**:
```python
from mcp.server.fastmcp import FastMCP
mcp = FastMCP("odoo")

@mcp.tool()
def create_invoice_draft(partner_name: str, amount: float, description: str, email: str = "") -> dict:
    ...

if __name__ == "__main__":
    mcp.run()
```

**stdout/stderr Split**: stdout reserved for MCP JSON-RPC; all logging to stderr + file (same as gmail_fastmcp.py).

### 3. Bank Statement CSV Format

**Decision**: Parse CSV files with flexible column detection. Required columns: `Date`, `Amount`, `Description`. Accept common variants: `date`/`DATE`, `amount`/`AMOUNT`/`Debit`/`Credit`, `description`/`DESCRIPTION`/`Narrative`/`Details`.

**Rationale**: Real bank export formats vary. Flexible column detection handles the most common UK/US bank CSV formats (Barclays, HSBC, NatWest, Chase) without requiring users to reformat files.

**CSV Row Classification**:
- `amount > 0` → credit (incoming payment / invoice candidate)
- `amount < 0` → debit (outgoing payment / expense candidate)
- `amount == 0` → skip (fee reversals, zero-value adjustments)

**Deduplication Key**: SHA-256 of `f"{date}|{amount:.2f}|{description}"` — stable, collision-resistant, handles re-uploads of the same file.

**Alternatives Considered**:
- Require fixed column names: simpler to implement but brittle for real bank data.
- XML/OFX/QIF formats: future scope; CSV covers the majority of bank export options.

### 4. Expense Category Classification

**Decision**: Keyword-based classification against a hardcoded list of 9 categories. Default to "Uncategorized" when no keyword matches.

**Rationale**: ML-based classification is overengineered for a local single-user tool. Keyword matching is transparent, auditable, and correctable by the user. The `odoo_expense_tracker.md` skill allows the user to override the auto-assigned category.

**Category → Keywords Mapping**:
| Category | Keywords |
|----------|----------|
| Software & Subscriptions | software, saas, subscription, license, hosting, cloud |
| Office Supplies | office, supplies, stationery, printer, paper |
| Travel & Transport | uber, taxi, transport, flight, hotel, travel, train, bus |
| Food & Entertainment | restaurant, cafe, food, lunch, dinner, coffee, entertainment |
| Utilities | electric, gas, water, internet, phone, broadband, utility |
| Marketing & Advertising | ads, advertising, marketing, facebook, google ads, campaign |
| Professional Services | lawyer, accountant, consultant, legal, professional, advisor |
| Equipment & Hardware | equipment, hardware, computer, laptop, monitor, server |
| Uncategorized | (default — no keyword match) |

### 5. Approval File Format for Financial Actions

**Decision**: Use the same `[AWAITING]_invoice_YYYYMMDD_AMOUNT.md` file format as the existing approval workflow, extending the approval metadata to include financial-specific fields.

**Rationale**: Consistent with the Silver Tier approval_processor.md skill. The user already understands this pattern. Extending with financial fields (`Invoice ID`, `Action Type`) is backward-compatible.

**File Format**:
```markdown
# Invoice Approval Request

## Approval Metadata
- **Status**: AWAITING
- **Type**: odoo_invoice
- **Action**: post_invoice
- **Submitted**: YYYY-MM-DD HH:MM:SS
- **Odoo Invoice ID**: [draft invoice ID]
- **Submitted by**: finance_watcher

## Invoice Details
- **Partner**: [name]
- **Amount**: £[amount]
- **Description**: [description from bank statement]
- **Bank Transaction Date**: YYYY-MM-DD
- **Source File**: Bank_Statements/[filename].csv

## Decision
- [ ] **APPROVE** — odoo_mcp will post invoice and log to Done/[POSTED]_
- [ ] **REJECT** — invoice stays in draft, file moves to Done/[REJECTED]_
```

### 6. Dashboard Section Update

**Decision**: Add a `## Financial Overview` section to `Dashboard.md`. The section is regenerated on each update by the `odoo_invoice_handler.md` skill calling `get_unpaid_invoices()` and `get_weekly_revenue()` from the Odoo MCP.

**Rationale**: Dashboard.md already exists and is the single pane of glass for the AI employee's status. A dedicated section is cleaner than a separate file.

**Dashboard Section Format**:
```markdown
## Financial Overview
*Last updated: YYYY-MM-DD HH:MM:SS*

| Metric | Value |
|--------|-------|
| Unpaid Invoices | N (£TOTAL) |
| Weekly Revenue | £AMOUNT |
| Odoo Status | Connected / Offline |

### Recent Transactions (Last 5)
| Date | Amount | Partner | Status |
|------|--------|---------|--------|
| ... | £... | ... | draft/posted |
```

### 7. Queuing Strategy for Offline Odoo

**Decision**: Write unprocessable transactions to `Needs_Action/queued/bank_YYYYMMDD_amount.md` with a `queued_at` timestamp. On next watcher cycle (or startup), retry queued items before processing new CSV files.

**Rationale**: File-based queue is consistent with the existing file-first architecture. No additional infrastructure (Redis, SQLite) required. Files are visible to the user if manual intervention is needed.

**Retry Limit**: One retry (as per constitution Principle V); if second attempt fails, move to `Needs_Action/errors/` with error report.

## Conclusions

All technical unknowns resolved. No blockers. Implementation can proceed with:
- `xmlrpc.client` (stdlib) for Odoo XML-RPC
- `FastMCP` pattern identical to `gmail_fastmcp.py`
- CSV with flexible column detection
- Keyword-based expense categorization (9 categories)
- Existing approval file format extended with financial fields
- File-based queue in `Needs_Action/queued/` for offline resilience
