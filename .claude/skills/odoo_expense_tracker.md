# Odoo Expense Tracker

## PURPOSE
Review and reclassify auto-categorized business expenses.
Provides visibility into outgoing bank transactions and allows correction of keyword-based
category assignments made automatically by the finance watcher.

**MCP Server**: `odoo` — tool: `categorize_expense`

## INPUT
- **Expense review files** in `Needs_Action/` matching `bank_*_*.md` (expense files)
- **User commands**: list, recategorize, confirm reviewed, show summary
- **Transaction IDs** from expense file metadata (for Odoo updates)

## OUTPUT
- **Recategorized expenses**: Odoo vendor bill line updated, review file category field updated
- **Confirmed expenses**: file moved to `Done/[REVIEWED]_expense_*.md`
- **All actions** logged to `Logs/actions.log`

## VALID EXPENSE CATEGORIES

The following categories are valid. When recategorizing, use the exact string:

1. `Software & Subscriptions` — SaaS tools, licenses, hosting
2. `Office Supplies` — stationery, printer supplies, paper
3. `Travel & Transport` — flights, hotels, taxis, trains
4. `Food & Entertainment` — restaurants, cafes, client entertainment
5. `Utilities` — electricity, gas, internet, phone bills
6. `Marketing & Advertising` — ad spend, campaigns, SEO
7. `Professional Services` — legal, accounting, consulting fees
8. `Equipment & Hardware` — computers, hardware, tech equipment
9. `Uncategorized` — no keyword match found (needs manual review)

## OPERATIONS

### Operation 1: List Recent Expenses

**Trigger**: User says "show recent expenses", "list expenses", "what expenses need review?", "show Needs_Action expenses"

**Instructions**:
1. Scan `Needs_Action/` for files matching `bank_*.md`
2. For each file, read:
   - Category (from `- **Category**:` line)
   - Amount (from `- **Amount**:` line)
   - Date (from `- **Date**:` line)
   - Vendor Description (from `- **Vendor Description**:` line)
3. Display as a table:
   ```
   Expenses Awaiting Review:
   | # | Date | Amount | Category | Vendor |
   |---|------|--------|----------|--------|
   | 1 | 2026-02-25 | £120.00 | Software & Subscriptions | Notion subscription renewal |
   | 2 | 2026-02-25 | £45.00 | Uncategorized | AMAZON BUSINESS |
   ```
4. Highlight `Uncategorized` items as they need manual review
5. If no files found: "No expenses awaiting review in Needs_Action/."

---

### Operation 2: Recategorize Expense

**Trigger**: User says "recategorize [expense/vendor/amount] as [category]", "change category of [item] to [category]"

**Instructions**:
1. Find the matching expense file in `Needs_Action/` by vendor name, amount, or filename
   - If multiple matches: show list and ask user to specify
   - If no match: list all expenses and ask user to specify
2. Read the `- **Transaction ID**:` field from the file
3. Validate the new category is in the VALID EXPENSE CATEGORIES list above
   - If invalid: list valid categories and ask user to choose
4. Call `categorize_expense(transaction_id=<id>, category=<new_category>)` via Odoo MCP
   - If `{"status": "categorized"}`: proceed to step 5
   - If `{"error": "odoo_unreachable"}`: STOP and report "Odoo is offline. Category update queued — please try again when Odoo is available."
   - If `{"error": "transaction_not_found"}`: report error and show transaction ID for debugging
5. Update the category field in the `Needs_Action/` review file:
   - Find `- **Category**:` line and replace with new category
6. Log to `Logs/actions.log`:
   ```
   YYYY-MM-DD HH:MM:SS | RECATEGORIZE_EXPENSE | [transaction_id] | [new_category] | [expense_id]
   ```
7. Confirm: "Recategorized [vendor] £[amount] from [old_category] to [new_category]. Odoo updated."

---

### Operation 3: Confirm Expense Reviewed

**Trigger**: User says "confirm [expense] reviewed", "mark [expense] as done", "expense [vendor] confirmed"

**Instructions**:
1. Find the matching expense file in `Needs_Action/`
2. Rename the file prefix: `bank_` → `[REVIEWED]_expense_`
   - Example: `bank_20260225_120.00_Software_and_Subscriptions.md` → `[REVIEWED]_expense_20260225_120.00.md`
3. Move file from `Needs_Action/` to `Done/[REVIEWED]_expense_*.md`
4. Log to `Logs/actions.log`:
   ```
   YYYY-MM-DD HH:MM:SS | CONFIRM_EXPENSE | [filename] | REVIEWED
   ```
5. Confirm: "Expense confirmed and moved to Done/[REVIEWED]_expense_*.md"

---

### Operation 4: Show Expense Summary

**Trigger**: User says "expense summary", "spending by category", "show expense breakdown"

**Instructions**:
1. Scan all expense files in `Needs_Action/` AND `Done/[REVIEWED]_expense_*`
2. Group by category and sum amounts
3. Display:
   ```
   Expense Summary:

   | Category | Count | Total |
   |----------|-------|-------|
   | Software & Subscriptions | 3 | £360.00 |
   | Office Supplies | 1 | £45.00 |
   | Uncategorized | 2 | £280.00 |

   Total expenses: £685.00
   Items needing review: 2 Uncategorized items
   ```
4. Suggest recategorizing any `Uncategorized` items

---

## EXAMPLES

### Example 1: Recategorize an Uncategorized expense
**Input**: User says "recategorize the Amazon Business expense as Office Supplies"

**Process**:
1. Find `Needs_Action/bank_20260225_200.00_Uncategorized.md`
2. Read Transaction ID: `a3f8c2d1...`
3. Validate: "Office Supplies" is a valid category ✅
4. Call `categorize_expense("a3f8c2d1...", "Office Supplies")` → `{"status": "categorized"}`
5. Update file: `- **Category**: Office Supplies`
6. Log: `2026-02-25 11:00:00 | RECATEGORIZE_EXPENSE | a3f8c2d1 | Office Supplies | 15`

**Output**: "Recategorized Amazon Business £200.00 from Uncategorized to Office Supplies. Odoo updated."

### Example 2: Confirm expense reviewed
**Input**: User says "confirm the Notion expense reviewed"

**Process**:
1. Find `Needs_Action/bank_20260225_120.00_Software_and_Subscriptions.md`
2. Rename to `[REVIEWED]_expense_20260225_120.00.md`
3. Move to `Done/`
4. Log: `2026-02-25 11:05:00 | CONFIRM_EXPENSE | bank_20260225_120.00_Software_and_Subscriptions.md | REVIEWED`

**Output**: "Expense confirmed and moved to Done/[REVIEWED]_expense_20260225_120.00.md"

## NOTES
- **Uncategorized items** need attention — the keyword classifier did not find a match
- **Transaction IDs** are SHA-256 hashes stored in the expense review file
- **Odoo is the source of truth** — category changes update the vendor bill record in Odoo
- **Log format**: `YYYY-MM-DD HH:MM:SS | ACTION | DETAIL | STATUS [| ODOO_ID]`
- **No approval required** for expense recategorization — this is an internal classification action
