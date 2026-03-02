# Odoo Invoice Handler

## PURPOSE
Manage the financial approval workflow for Odoo ERP integration.
Route approved invoices to Odoo for posting, handle rejections, and update the financial dashboard.
This is the enforcement point for Constitution Principle I (Human-in-the-Loop) for all financial actions.

**MCP Server**: `odoo` — tools: `post_invoice`, `get_unpaid_invoices`, `get_weekly_revenue`

## INPUT
- **Approval files** in `Pending_Approval/` with prefix `[AWAITING]_invoice_*`
- **User commands**: approve, reject, list pending, batch approve, update dashboard
- **Odoo invoice IDs** from approval file metadata

## OUTPUT
- **Approved invoices**: posted in Odoo, file moved to `Done/[POSTED]_*.md`
- **Rejected invoices**: invoice stays draft in Odoo, file moved to `Done/[REJECTED]_*.md`
- **Dashboard**: `Dashboard.md` `## Financial Overview` section updated
- **All actions** logged to `Logs/actions.log`

## OPERATIONS

### Operation 1: List Pending Invoices

**Trigger**: User says "list pending invoices", "what invoices need approval?", "show awaiting approvals"

**Instructions**:
1. Scan `Pending_Approval/` for files matching `[AWAITING]_invoice_*`
2. For each file, read the approval metadata:
   - Partner name (from `- **Partner**:` line)
   - Amount (from `- **Amount**:` line)
   - Submitted date (from `- **Submitted**:` line)
   - Match confidence (from `- **Match Confidence**:` line)
3. Display as a table:
   ```
   Pending Invoice Approvals:
   | # | File | Partner | Amount | Submitted | Match |
   |---|------|---------|--------|-----------|-------|
   | 1 | [AWAITING]_invoice_20260225_500.00.md | Acme Corp | £500.00 | 2026-02-25 10:00 | exact |
   ```
4. If no files found: "No invoices awaiting approval."

---

### Operation 2: Approve Invoice

**Trigger**: User says "approve invoice [filename or number]", "approve [partner name] invoice", "approve the £[amount] invoice"

**Instructions**:
1. Find the matching `[AWAITING]_invoice_*.md` file in `Pending_Approval/`
   - Match by filename, partial name, partner name, or amount
   - If multiple matches: list them and ask user to specify
   - If none found: list all pending and ask user to specify
2. Read the file to extract `Odoo Invoice ID` from `- **Odoo Invoice ID**:` line
3. Call `post_invoice(invoice_id=<id>)` via Odoo MCP
   - If `{"status": "ok"}`: proceed to step 4
   - If `{"error": "odoo_unreachable"}`: STOP and tell user "Odoo is offline. Invoice cannot be posted. Try again when Odoo is available."
   - If `{"error": "odoo_error"}`: STOP and report the error message
4. Update the approval file:
   - Change prefix from `[AWAITING]_` to `[POSTED]_`
   - Append to file:
     ```markdown
     ## Decision
     - [X] **APPROVE** — posted to Odoo at [TIMESTAMP]
     - **Decided By**: user
     - **Decided At**: [YYYY-MM-DD HH:MM:SS]
     ```
5. Move file from `Pending_Approval/` to `Done/[POSTED]_*.md`
6. Log to `Logs/actions.log`:
   ```
   YYYY-MM-DD HH:MM:SS | APPROVE_INVOICE | [filename] | POSTED | [invoice_id]
   ```
7. Confirm: "Approved and posted invoice [invoice_name] for [partner] £[amount]. File moved to Done/[POSTED]_*.md"

---

### Operation 3: Reject Invoice

**Trigger**: User says "reject invoice [filename]" with optional reason

**Instructions**:
1. Find the matching `[AWAITING]_invoice_*.md` file in `Pending_Approval/`
2. Read the file — do NOT call `post_invoice` (invoice stays draft in Odoo)
3. Update the approval file:
   - Change prefix from `[AWAITING]_` to `[REJECTED]_`
   - Append to file:
     ```markdown
     ## Decision
     - [X] **REJECT** — not posted
     - **Decided By**: user
     - **Decided At**: [YYYY-MM-DD HH:MM:SS]
     - **Reason**: [user-provided reason or "No reason given"]
     ```
4. Move file from `Pending_Approval/` to `Done/[REJECTED]_*.md`
5. Log to `Logs/actions.log`:
   ```
   YYYY-MM-DD HH:MM:SS | REJECT_INVOICE | [filename] | REJECTED
   ```
6. Confirm: "Rejected invoice for [partner] £[amount]. Invoice remains in draft in Odoo. File moved to Done/[REJECTED]_*.md"

---

### Operation 4: Batch Approve

**Trigger**: User says "approve all pending invoices", "batch approve invoices"

**Instructions**:
1. List all `[AWAITING]_invoice_*` files in `Pending_Approval/`
2. If none: "No invoices awaiting approval."
3. Display the full list with partners and amounts
4. Confirm with user: "Approve all [N] invoices? (yes/no)"
5. If confirmed: process each invoice using Operation 2 sequentially
6. Log each action individually (one log entry per invoice)
7. Report: "[N] invoices processed: [approved_count] posted, [error_count] failed"

---

### Operation 5: Update Financial Dashboard

**Trigger**: User says "update financial dashboard", "refresh dashboard", "update dashboard", "show financial summary"

**Instructions**:
1. Call `get_unpaid_invoices()` via Odoo MCP
   - If error: set status to "Offline", skip unpaid count
   - If success: compute count and sum of `amount_due`
2. Call `get_weekly_revenue()` via Odoo MCP
   - If error: set weekly revenue to "Unavailable"
   - If success: use `total` value
3. Build "Recent Transactions" by reading last 20 lines of `Logs/actions.log`:
   - Filter lines containing `CREATE_INVOICE_DRAFT` or `POST_INVOICE`
   - Extract date, amount, partner from log entry
   - Take the last 5 matching entries
4. Rewrite the `## Financial Overview` section in `Dashboard.md`:
   ```markdown
   ## Financial Overview
   *Last updated: YYYY-MM-DD HH:MM:SS*

   | Metric | Value |
   |--------|-------|
   | Unpaid Invoices | N (£TOTAL) |
   | Weekly Revenue | £AMOUNT (Mon-Sun) |
   | Odoo Status | Connected / Offline |

   ### Recent Transactions (Last 5)
   | Date | Amount | Partner | Status |
   |------|--------|---------|--------|
   | YYYY-MM-DD | £500.00 | Acme Corp | posted |
   ```
5. If the `## Financial Overview` section already exists: replace it entirely
6. If it does not exist: append it at the end of the file
7. Log: `YYYY-MM-DD HH:MM:SS | UPDATE_DASHBOARD | Financial Overview | OK`
8. Confirm: "Dashboard updated. N unpaid invoices, £X weekly revenue, Odoo: [status]"

---

## STATE MACHINE

```
finance_watcher detects CSV credit
  → Odoo draft invoice created
    → Pending_Approval/[AWAITING]_invoice_*.md

User approves:
  [AWAITING]_invoice_*.md
    → post_invoice(id) called
      → Odoo invoice state: draft → posted
    → file: Done/[POSTED]_invoice_*.md
    → Log: APPROVE_INVOICE | POSTED

User rejects:
  [AWAITING]_invoice_*.md
    → Odoo invoice stays: draft
    → file: Done/[REJECTED]_invoice_*.md
    → Log: REJECT_INVOICE | REJECTED
```

## EXAMPLES

### Example 1: Approve a specific invoice
**Input**: User says "approve the Acme Corp invoice"

**Process**:
1. Find `Pending_Approval/[AWAITING]_invoice_20260225_500.00.md`
2. Extract Odoo Invoice ID: 42
3. Call `post_invoice(invoice_id=42)` → `{"status": "ok"}`
4. Rename and move to `Done/[POSTED]_invoice_20260225_500.00.md`
5. Log: `2026-02-25 10:15:00 | APPROVE_INVOICE | invoice_20260225_500.00.md | POSTED | 42`

**Output**: "Approved and posted invoice INV/2026/00001 for Acme Corp £500.00. File moved to Done/[POSTED]_invoice_20260225_500.00.md"

### Example 2: Reject an invoice with reason
**Input**: User says "reject the invoice for Unknown, reason: partner name not recognized"

**Process**:
1. Find `Pending_Approval/[AWAITING]_invoice_20260225_150.00.md`
2. Rename and move to `Done/[REJECTED]_invoice_20260225_150.00.md`
3. Append rejection reason to file
4. Log: `2026-02-25 10:20:00 | REJECT_INVOICE | invoice_20260225_150.00.md | REJECTED`

**Output**: "Rejected invoice. Invoice remains in draft in Odoo. Reason: partner name not recognized"

### Example 3: Update dashboard
**Input**: User says "update financial dashboard"

**Process**:
1. `get_unpaid_invoices()` → 3 invoices, total £1,250
2. `get_weekly_revenue()` → £2,750 this week
3. Read last 5 finance log entries
4. Rewrite `## Financial Overview` in Dashboard.md

**Output**: "Dashboard updated. 3 unpaid invoices (£1,250), £2,750 weekly revenue, Odoo: Connected"

## NOTES
- **NEVER call `post_invoice` without user confirmation** — this is the enforcement of Human-in-the-Loop
- **Odoo invoice ID** is in the approval file under `- **Odoo Invoice ID**:`
- **Draft invoices are safe** — they do not affect accounting until posted
- **Log format**: `YYYY-MM-DD HH:MM:SS | ACTION | TARGET | STATUS [| ODOO_ID]`
- **Dashboard section marker**: look for `## Financial Overview` heading to find the section to replace
- **Batch operations** still require user confirmation ("approve all? yes/no") before processing
