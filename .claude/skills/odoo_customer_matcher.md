# Odoo Customer Matcher

## PURPOSE
Match incoming bank payments to existing open customer invoices in Odoo.
Create new customer records when unrecognized partners appear in transactions.
Surface unmatched payments for manual reconciliation.

**MCP Server**: `odoo` — tools: `match_payment_to_invoice`, `create_customer`

## INPUT
- **User commands**: match payment, create customer, show unmatched
- **Payment details**: amount, date, description from bank transaction
- **Approval files** in `Pending_Approval/` with match_confidence metadata

## OUTPUT
- **Match results**: confidence level (exact/partial/unmatched) with matched invoice details
- **New customers**: created in Odoo res.partner
- **Unmatched list**: approval files where manual reconciliation is needed
- **All actions** logged to `Logs/actions.log`

## MATCHING CONFIDENCE LEVELS

| Level | Meaning | Action |
|-------|---------|--------|
| `exact` | Partner name in description AND amount matches within £0.01 | Approve to reconcile |
| `partial` | Partner name in description but amount differs | Review — may be partial payment |
| `unmatched` | No partner name found in description | Manual review required |

## OPERATIONS

### Operation 1: Match Payment to Invoice

**Trigger**: User says "match payment [amount] from [description]", "who paid [amount] on [date]?", "find invoice for [description]"

**Instructions**:
1. Extract payment details from user message:
   - `description`: the bank transaction narrative
   - `amount`: payment amount (positive)
   - `date`: payment date (YYYY-MM-DD, use today if not specified)
2. Call `match_payment_to_invoice(description=<desc>, amount=<amount>, date_str=<date>)` via Odoo MCP
3. Display result based on confidence:
   - **exact**: "Found exact match: [invoice_name] for [partner] £[invoice_amount]. This payment reconciles that invoice."
   - **partial**: "Found partial match: [invoice_name] for [partner] £[invoice_amount]. Payment amount differs — may be partial payment or different transaction."
   - **unmatched**: "No matching invoice found for this payment. The payment description does not contain a recognizable customer name."
   - **error**: Report the error and suggest checking Odoo connection
4. For exact/partial matches, offer: "Would you like to approve the invoice for posting?"

---

### Operation 2: Create Customer

**Trigger**: User says "create customer [name]", "add customer [name] [email]", "register new client [name]"

**Instructions**:
1. Extract customer details from user message:
   - `name`: required (company/person name)
   - `email`: optional (ask if not provided and important)
   - `phone`: optional
   - `address`: optional
2. Call `create_customer(name=<name>, email=<email>, phone=<phone>, address=<address>)` via Odoo MCP
3. Display result:
   - If `created=True`: "Created new customer: [name] (Partner ID: [id]) in Odoo."
   - If `created=False`: "Customer [name] already exists in Odoo (Partner ID: [id]). No duplicate created."
   - If error: Report the error message

---

### Operation 3: Show Unmatched Payments

**Trigger**: User says "show unmatched payments", "which payments need reconciliation?", "list pending payments without invoice match"

**Instructions**:
1. Scan `Pending_Approval/[AWAITING]_invoice_*` files
2. For each file, read the match confidence line: `- **Match Confidence**:`
3. Filter files where confidence is `unmatched` or `partial`
4. Display:
   ```
   Payments Needing Reconciliation:

   UNMATCHED (no invoice found):
   | File | Partner | Amount | Date |
   |------|---------|--------|------|
   | [AWAITING]_invoice_20260225_300.00.md | Unknown | £300.00 | 2026-02-25 |

   PARTIAL MATCH (amount differs):
   | File | Partner | Amount | Matched Invoice | Invoice Amount |
   |------|---------|--------|-----------------|----------------|
   | [AWAITING]_invoice_20260225_450.00.md | Acme Corp | £450.00 | INV/2026/00001 | £500.00 |
   ```
5. For each unmatched item: "Suggestion: Use `match payment` to search for a matching invoice, or create a new customer if this is from a new client."

---

### Operation 4: Bulk Match Check

**Trigger**: User says "check all pending payments for matches", "run payment matching on all pending"

**Instructions**:
1. Scan all `Pending_Approval/[AWAITING]_invoice_*` files
2. For each file, read: description, amount, date, current match_confidence
3. For files with `unmatched` confidence, call `match_payment_to_invoice` to re-check
   - (Odoo may now have new invoices that weren't there when the transaction was first processed)
4. Update the match_confidence field in the file if a match is now found
5. Report: "Checked [N] payments. Found [M] new matches."

---

## EXAMPLES

### Example 1: Match a payment
**Input**: User says "match payment £500 from 'Payment Acme Corp Feb 2026'"

**Process**:
1. Call `match_payment_to_invoice("Payment Acme Corp Feb 2026", 500.0, "2026-02-25")`
2. Returns: `{"match_confidence": "exact", "invoice_id": 42, "invoice_name": "INV/2026/00001", "partner": "Acme Corp", "invoice_amount": 500.0}`

**Output**: "Found exact match: INV/2026/00001 for Acme Corp £500.00. This payment reconciles that invoice. Would you like to approve the invoice for posting?"

### Example 2: Create a new customer
**Input**: User says "create customer Beta Industries, email: accounts@beta.com"

**Process**:
1. Call `create_customer("Beta Industries", "accounts@beta.com")`
2. Returns: `{"partner_id": 12, "name": "Beta Industries", "created": true}`

**Output**: "Created new customer: Beta Industries (Partner ID: 12) in Odoo."

### Example 3: Show unmatched payments
**Input**: User says "show unmatched payments"

**Process**:
1. Scan Pending_Approval/ for AWAITING invoice files
2. Filter by match_confidence: unmatched or partial
3. Display reconciliation table

**Output**: List of payments needing manual reconciliation with suggested actions.

## NOTES
- **Payment matching runs automatically** when the finance watcher processes CSV files — this skill allows manual re-checking or conversational matching
- **Exact matches** are high-confidence — the partner name appears in the description AND the amount matches within £0.01
- **Partial matches** need review — the partner name matches but the amount differs (could be partial payment, different invoice, or coincidence)
- **Unmatched** payments still create draft invoices — a new invoice is created even when no match is found, to ensure all credits are captured
- **Log format**: `YYYY-MM-DD HH:MM:SS | MATCH_PAYMENT | description | CONFIDENCE | invoice_id`
