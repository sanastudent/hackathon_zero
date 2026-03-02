# Quickstart: Odoo ERP Integration

**Feature**: 003-odoo-erp-integration
**Date**: 2026-02-25

## Prerequisites

1. **Odoo 19 Community** running at `http://localhost:8069`
   - Database named `odoo` (or as configured in `.env`)
   - User `admin` with Accounting module enabled
   - Chart of Accounts configured (required for invoicing)

2. **Python environment** with `mcp[cli]` already installed (existing Silver Tier requirement)

3. **`.env` file** at project root with Odoo credentials added:
   ```
   ODOO_URL=http://localhost:8069
   ODOO_DB=odoo
   ODOO_USER=admin
   ODOO_PASSWORD=your_password_here
   ```

4. **`.mcp.json`** updated with the `odoo` server entry (done during implementation)

---

## Scenario 1: First-Time Odoo Connection Test

**Goal**: Verify Claude Code can communicate with Odoo via the MCP server.

1. Start Claude Code (or restart to reload `.mcp.json`)
2. Ask: *"How many unpaid invoices do we have?"*
3. Claude calls `get_unpaid_invoices()` via Odoo MCP
4. Expected: `[]` (empty list if no invoices yet) or a list of existing unpaid invoices
5. Verify: `Logs/actions.log` contains `GET_UNPAID_INVOICES | 0 unpaid invoices | OK`

**If it fails**: Check Odoo is running at the URL in `.env` and credentials are correct.

---

## Scenario 2: Bank Statement → Draft Invoice → Approval → Posted

**Goal**: End-to-end flow from bank CSV to posted invoice.

### Step 1: Prepare a bank statement CSV
Create `Bank_Statements/test_statement_20260225.csv`:
```csv
Date,Amount,Description
2026-02-25,500.00,Payment from Acme Corp invoice Feb 2026
2026-02-25,-120.00,Notion subscription renewal
```

### Step 2: Finance watcher detects the file
- The `finance_watcher.py` (running as a background process or triggered manually) detects the new CSV
- Row 1 (credit £500): Creates draft invoice in Odoo for "Acme Corp"
- Row 2 (debit £120): Creates expense record in Odoo, auto-categorizes as "Software & Subscriptions"
- Two action files appear:
  - `Pending_Approval/[AWAITING]_invoice_20260225_500.00.md`
  - `Needs_Action/bank_20260225_-120.00_Software_Subscriptions.md`

### Step 3: Review and approve the invoice
Open `Pending_Approval/[AWAITING]_invoice_20260225_500.00.md`. Review the details:
- Partner: Acme Corp
- Amount: £500.00
- Description: Payment from Acme Corp invoice Feb 2026

Mark the approval checkbox: `- [X] **APPROVE**`

### Step 4: Approval processor routes to Odoo
Ask Claude: *"Process pending approvals"*
- Claude reads the approval file, sees `APPROVE` checked
- Calls Odoo to post the invoice (`action_post`)
- Moves file to `Done/[POSTED]_invoice_20260225_500.00.md`
- Logs: `2026-02-25 10:15:00 | POST_INVOICE | Acme Corp £500.00 | POSTED | 42`

### Step 5: Verify in Odoo
- Open Odoo → Accounting → Customers → Invoices
- Invoice INV/2026/XXXXX should show state: "Posted"

---

## Scenario 3: Odoo Offline — Queued Transactions

**Goal**: Verify graceful handling when Odoo is unreachable.

1. Stop Odoo (or set `ODOO_URL=http://localhost:9999` in `.env` to simulate offline)
2. Drop a new bank statement CSV into `Bank_Statements/`
3. Finance watcher attempts to create invoice — Odoo unreachable
4. Transaction written to `Needs_Action/queued/bank_20260225_500.00.md`
5. Log: `QUEUE | bank_20260225_500.00 | ODOO_OFFLINE`

**Recovery**:
1. Restore Odoo connection
2. Ask Claude: *"Process queued bank transactions"*
3. Claude reads queued files, retries Odoo calls
4. Queued file moves to `Pending_Approval/[AWAITING]_invoice_*.md` as normal

---

## Scenario 4: Dashboard Financial Update

**Goal**: See financial metrics in Dashboard.md.

Ask Claude: *"Update the financial dashboard"*

Claude calls:
1. `get_unpaid_invoices()` → gets count and total
2. `get_weekly_revenue()` → gets week's collected revenue

Dashboard.md `## Financial Overview` section updated:
```markdown
## Financial Overview
*Last updated: 2026-02-25 10:30:00*

| Metric | Value |
|--------|-------|
| Unpaid Invoices | 3 (£1,250.00) |
| Weekly Revenue | £2,750.00 |
| Odoo Status | Connected |

### Recent Transactions (Last 5)
| Date | Amount | Partner | Status |
|------|--------|---------|--------|
| 2026-02-25 | £500.00 | Acme Corp | posted |
| 2026-02-24 | £750.00 | Beta Ltd | posted |
...
```

---

## Scenario 5: Expense Categorization Override

**Goal**: Correct an auto-assigned expense category.

1. A bank debit of `-£200` with description "AMAZON BUSINESS" was auto-categorized as "Uncategorized" (no keyword match)
2. `Needs_Action/bank_20260225_-200.00_Uncategorized.md` created
3. Ask Claude: *"Re-categorize the Amazon Business expense as Office Supplies"*
4. Claude calls `categorize_expense(transaction_id="...", category="Office Supplies")`
5. Odoo expense record updated; log entry written

---

## Scenario 6: Payment Matching

**Goal**: Link an incoming payment to an existing open invoice.

1. Open invoice exists: "Delta Services - £1,000.00" (INV/2026/00003)
2. Bank statement arrives: `2026-02-25, 1000.00, Payment Delta Services invoice`
3. Finance watcher calls `match_payment_to_invoice("Payment Delta Services invoice", 1000.00, "2026-02-25")`
4. Returns: `{"match_confidence": "exact", "invoice_id": 38, "partner": "Delta Services"}`
5. Approval file created with match details: `[AWAITING]_invoice_20260225_1000.00.md`
6. On approval: invoice marked as paid in Odoo

---

## File Layout After First Use

```
Bank_Statements/
  test_statement_20260225.csv     ← input CSV
Needs_Action/
  bank_20260225_-120.00_Software_Subscriptions.md  ← expense review
  queued/
    bank_20260225_500.00.md       ← offline queue (if Odoo was down)
Pending_Approval/
  [AWAITING]_invoice_20260225_500.00.md   ← awaiting approval
Done/
  [POSTED]_invoice_20260225_500.00.md     ← approved and posted
  [REJECTED]_invoice_20260225_300.00.md  ← rejected (stays draft in Odoo)
Logs/
  actions.log                     ← all financial operations
Dashboard.md                      ← updated with Financial Overview section
```

## Common Issues

| Issue | Cause | Fix |
|-------|-------|-----|
| "odoo_unreachable" error | Odoo not running or wrong URL | Check Odoo is started; verify ODOO_URL in .env |
| "auth_failed" error | Wrong credentials | Verify ODOO_USER and ODOO_PASSWORD in .env |
| Duplicate invoices not prevented | Dedup file missing or corrupted | Check `.claude/utils/.finance_dedupe.json` exists and is valid JSON |
| CSV not detected | Wrong folder or file extension | Ensure file is `.csv` in `Bank_Statements/` directory |
| Category "Uncategorized" always | Description keywords don't match | Use `categorize_expense` tool to manually reassign |
