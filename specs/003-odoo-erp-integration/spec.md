# Feature Specification: Odoo ERP Integration

**Feature Branch**: `003-odoo-erp-integration`
**Created**: 2026-02-25
**Status**: Draft
**Tier**: Gold

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Bank Transaction to Draft Invoice (Priority: P1)

As an AI employee monitoring the business bank account, when a new bank transaction is detected in the incoming statement file, I automatically create a draft invoice in the accounting system and queue an approval request for the business owner to review before anything is posted.

**Why this priority**: This is the core Gold Tier value proposition — converting raw financial data into structured, reviewable accounting records without manual data entry. All other stories depend on transactions being captured first.

**Independent Test**: Drop a CSV bank statement file containing a new income transaction into the monitored folder. Verify a draft invoice appears in the accounting system and an `[AWAITING]_invoice_*.md` file appears in `Pending_Approval/`.

**Acceptance Scenarios**:

1. **Given** a bank statement CSV is placed in the monitored folder with a new income transaction, **When** the finance watcher detects the file, **Then** a draft invoice is created in the accounting system within 60 seconds with the correct amount, description, and partner name.
2. **Given** a draft invoice is created, **When** the system generates the approval request, **Then** an `[AWAITING]_invoice_YYYYMMDD_amount.md` file appears in `Pending_Approval/` containing the partner name, amount, and description.
3. **Given** the same transaction file is re-processed, **When** the watcher runs again, **Then** no duplicate invoice or approval file is created.

---

### User Story 2 - Human Approval Gates Financial Posting (Priority: P2)

As a business owner, when the AI creates a draft invoice or financial record, I review the approval request file, mark it approved or rejected, and the system acts accordingly — posting the invoice to the accounting system on approval, or archiving it on rejection — without any financial record being committed without my explicit sign-off.

**Why this priority**: Human-in-the-loop is a constitutional requirement for all financial actions. No invoice may be posted, no customer created with financial impact, without explicit approval. This protects against errors, fraud, and data corruption.

**Independent Test**: With a draft invoice in `Pending_Approval/`, manually mark the approval file as approved. Verify the invoice is posted in the accounting system and the file moves to `Done/[POSTED]_*.md` with an audit log entry.

**Acceptance Scenarios**:

1. **Given** an `[AWAITING]_invoice_*.md` exists in `Pending_Approval/`, **When** the business owner marks it approved, **Then** the corresponding invoice is posted in the accounting system and moved to `Done/[POSTED]_*.md`.
2. **Given** an `[AWAITING]_invoice_*.md` exists in `Pending_Approval/`, **When** the business owner marks it rejected, **Then** the invoice remains in draft state (not posted) and the file moves to `Done/[REJECTED]_*.md` with the rejection logged.
3. **Given** any financial action is attempted, **When** no approval file exists or it is not marked approved, **Then** the accounting system record remains in draft and no posting occurs.

---

### User Story 3 - Financial Dashboard at a Glance (Priority: P3)

As a business owner, I open my Dashboard.md file and immediately see the current financial health of the business: how many invoices are unpaid, what revenue has been collected this week, the five most recent transactions, and whether the accounting system is reachable.

**Why this priority**: Visibility without action overhead. The dashboard surfaces financial status passively so the business owner stays informed without running reports manually.

**Independent Test**: After processing at least one transaction and one payment, verify Dashboard.md shows accurate unpaid invoice count, non-zero weekly revenue, and at least one recent transaction entry.

**Acceptance Scenarios**:

1. **Given** the accounting system has unpaid invoices, **When** Dashboard.md is opened, **Then** the unpaid invoice count is accurate and matches the accounting system.
2. **Given** payments were received this week, **When** Dashboard.md is opened, **Then** the weekly revenue figure is correct.
3. **Given** the accounting system is unreachable, **When** Dashboard.md is opened, **Then** the Odoo connection status shows "Offline" rather than stale data.

---

### User Story 4 - Expense Categorization (Priority: P4)

As an AI employee, when an outgoing bank transaction is detected, I assign it to a predefined business expense category (e.g., "Office Supplies", "Software", "Travel") and log it, so the business owner has categorized expenses without manual bookkeeping.

**Why this priority**: Outgoing transactions are lower urgency than invoice creation but still require capture and classification. Categorized expenses enable accurate financial reporting.

**Independent Test**: Place a CSV with an outgoing transaction into the monitored folder. Verify an expense record is created in the accounting system with a category assigned, and an action item appears in `Needs_Action/` for review.

**Acceptance Scenarios**:

1. **Given** an outgoing bank transaction is detected, **When** the finance watcher processes it, **Then** the transaction is classified into a business expense category and an expense record is created in the accounting system.
2. **Given** an expense record is created, **When** the business owner reviews the `Needs_Action/` file, **Then** the category, amount, date, and vendor description are all present.

---

### User Story 5 - Payment-to-Invoice Matching (Priority: P5)

As an AI employee, when an incoming payment is detected, I search existing open invoices to find the corresponding receivable and link the payment to it, so the business owner sees matched payments rather than unallocated deposits.

**Why this priority**: Payment matching reduces manual reconciliation work. It is lower priority than invoice creation because it operates on already-created invoices.

**Independent Test**: Create an open invoice in the accounting system, then place a bank CSV with a matching incoming payment. Verify the payment is matched to the correct invoice and flagged for approval.

**Acceptance Scenarios**:

1. **Given** an open invoice exists for "Acme Corp - $500", **When** an incoming payment of $500 with description containing "Acme" is detected, **Then** the payment is matched to that invoice and an approval request is created for the match.
2. **Given** no matching invoice exists, **When** an incoming payment is processed, **Then** a new draft invoice is created and the payment is noted as unmatched in the approval file.

---

### Edge Cases

- What happens when a bank transaction file contains a duplicate entry from a previously processed batch?
- How does the system handle a transaction with an unrecognizable partner name?
- What happens when the accounting system is unreachable during invoice creation?
- What if an approval file is marked both approved and rejected (corrupted state)?
- How are transactions with zero-dollar amounts handled?
- What happens when a payment amount only partially matches an open invoice?
- How does the system behave if the bank CSV file is malformed or missing required columns?
- What happens when two transactions arrive simultaneously for the same partner?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST monitor a designated folder for new bank statement files and process them without manual initiation.
- **FR-002**: System MUST parse bank statement files and extract: transaction date, amount, direction (incoming/outgoing), and description.
- **FR-003**: System MUST create draft invoice records in the accounting system for each new incoming transaction, with status set to "draft" (not posted).
- **FR-004**: System MUST NOT post any invoice to the accounting system without an explicit human approval signal.
- **FR-005**: System MUST create an approval request file in `Pending_Approval/` for every financial action, named `[AWAITING]_invoice_YYYYMMDD_amount.md`, containing partner, amount, description, and action type.
- **FR-006**: System MUST post the corresponding invoice and move the approval file to `Done/[POSTED]_*.md` when a human marks an approval request as approved.
- **FR-007**: System MUST archive the approval file to `Done/[REJECTED]_*.md` and leave the invoice in draft when a human marks a request as rejected.
- **FR-008**: System MUST classify outgoing bank transactions into predefined business expense categories and create expense records in the accounting system.
- **FR-009**: System MUST search existing open invoices when processing an incoming payment and create a match link when the partner name and amount correspond.
- **FR-010**: System MUST create a new customer record in the accounting system when a transaction involves a partner not already in the system.
- **FR-011**: System MUST update `Dashboard.md` with: total unpaid invoice count, current week revenue total, last 5 transactions (date, amount, partner), and accounting system connection status.
- **FR-012**: System MUST log all financial operations (transaction detected, invoice created, approval requested, approval received, invoice posted, rejection recorded) to `Logs/actions.log` with ISO-8601 timestamps.
- **FR-013**: System MUST deduplicate transactions using a persistent state store, so reprocessing the same file does not create duplicate invoices or approval requests.
- **FR-014**: System MUST queue unprocessed transactions locally when the accounting system is unavailable and retry processing when the connection is restored.
- **FR-015**: System MUST expose accounting operations as tools callable by the AI agent (not hardcoded scripts), enabling conversational triggering of invoice lookup, customer creation, and revenue queries.

### Key Entities

- **Bank Transaction**: A financial movement from the bank statement. Attributes: transaction date, amount, direction (credit/debit), description text, processing status (pending/processed/failed), source file reference.
- **Invoice**: A business receivable record in the accounting system. Attributes: partner name, amount, description, issue date, status (draft/posted/cancelled), accounting system ID.
- **Expense Record**: A classified outgoing transaction. Attributes: transaction date, amount, vendor description, expense category, accounting system ID.
- **Approval Request**: A file-based record of a pending financial action awaiting human decision. Attributes: action type (create_invoice/post_invoice/categorize_expense/match_payment), financial details, creation timestamp, status (awaiting/approved/rejected).
- **Customer**: A business partner in the accounting system. Attributes: name, email, phone, address, accounting system ID.
- **Payment Match**: A link between an incoming payment and an existing open invoice. Attributes: payment amount, invoice ID, match confidence (exact/partial/unmatched).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A new income transaction in a bank statement file becomes a reviewable draft invoice within 60 seconds of the file being detected.
- **SC-002**: 100% of financial postings require and are gated by an explicit human approval — zero invoices are posted without approval signals.
- **SC-003**: Dashboard financial metrics (unpaid invoice count, weekly revenue) are accurate within 5 minutes of any change in the accounting system.
- **SC-004**: Zero duplicate invoices are created when the same bank statement file is processed more than once.
- **SC-005**: All financial actions are traceable in the audit log — a complete chain from transaction detection to posting can be reconstructed from log entries alone.
- **SC-006**: When the accounting system goes offline, queued transactions are automatically retried and processed within 2 minutes of reconnection, with no data loss.
- **SC-007**: Payment matching correctly links incoming payments to existing invoices in at least 80% of cases where the transaction description contains a recognizable partner name.
- **SC-008**: Expense categorization assigns a category to 100% of outgoing transactions (defaulting to "Uncategorized" when no keyword match is found, rather than failing).

## Assumptions

- Bank statement data is provided as CSV files deposited into a monitored folder; real-time banking API integration is out of scope.
- Expense categories are a fixed predefined list (not learned or AI-generated); configuration of this list is an operational concern.
- The accounting system runs locally on the same machine and is accessible via the local network; cloud-hosted accounting is out of scope for this tier.
- The existing Silver Tier approval workflow (file-based `Pending_Approval/` and `Done/` pattern) is the mechanism used for financial approval — no new UI is required.
- All financial actions that require approval use the same approval file format already established in Silver Tier.
- Currency is single-currency (no multi-currency conversion required in this tier).
- Customer deduplication uses name-matching as the primary strategy; sophisticated fuzzy matching is out of scope.
