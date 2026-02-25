# Approval Processor

## PURPOSE
Manage the approval queue for all external actions (email sending, LinkedIn posting). Gate every external action through explicit human approval before execution. This is the enforcement point for Constitution Principle I (Human-in-the-Loop, NON-NEGOTIABLE).

## INPUT
- **Draft files** in `Plans/` (email drafts or LinkedIn post drafts)
- **Pending items** in `Pending_Approval/` (items awaiting decision)
- **User commands**: submit, approve, reject, batch approve, batch reject

## OUTPUT
- **Submitted items** moved to `Pending_Approval/[AWAITING]_*.md`
- **Approved items** routed to execution skill (email_sender or linkedin_poster)
- **Rejected items** returned to `Plans/[REJECTED]_*.md`
- **All actions** logged to `Logs/actions.log`

## OPERATIONS

### Operation 1: Submit for Approval

**Trigger**: User says "submit [filename] for approval" or "send [filename] to approval"

**Instructions**:
1. **Read the draft file** from `Plans/`
2. **Detect type** from file content:
   - If file contains TO, SUBJECT, BODY fields → type is `email`
   - If file contains LinkedIn post content or filename starts with `linkedin_` → type is `linkedin`
   - If type cannot be determined → ask user to clarify
3. **Validate by type**:
   - **Email**: MUST have TO, SUBJECT, and BODY fields. If missing, move to `Needs_Action/errors/` with details of missing fields
   - **LinkedIn**: Post text MUST be ≤ 3000 characters. If too long, return to user with character count
4. **Add approval metadata** section to the file:
   ```markdown
   ---
   ## Approval Metadata
   - **Type**: [email|linkedin]
   - **Submitted**: [YYYY-MM-DD HH:MM:SS]
   - **Status**: AWAITING
   - **Target Skill**: [email_sender|linkedin_poster]
   - **Original File**: Plans/[original-filename].md
   ```
5. **Rename file** with `[AWAITING]_` prefix
6. **Move file** from `Plans/` to `Pending_Approval/`
7. **Log action** to `Logs/actions.log`:
   ```
   YYYY-MM-DD HH:MM:SS | SUBMIT | [filename] | AWAITING_APPROVAL
   ```
8. **Confirm** to user: "Submitted [filename] for approval. Item is now in Pending_Approval/ awaiting your decision."

### Operation 2: Approve Item

**Trigger**: User says "approve [filename]" or references a specific item to approve

**Instructions**:
1. **Find the item** in `Pending_Approval/` with `[AWAITING]_` prefix
   - If not found, list all awaiting items and ask user to specify
2. **Change prefix** from `[AWAITING]_` to `[APPROVED]_`
3. **Update approval metadata** in the file:
   ```markdown
   - **Status**: APPROVED
   - **Decision**: approved
   - **Decided By**: user
   - **Decided At**: [YYYY-MM-DD HH:MM:SS]
   ```
4. **Log action** to `Logs/actions.log`:
   ```
   YYYY-MM-DD HH:MM:SS | APPROVE | [filename] | APPROVED
   ```
5. **Route to execution skill** based on type in metadata:
   - `email` → Invoke `email_sender` skill with the approved file
   - `linkedin` → Invoke `linkedin_poster` skill (publish mode) with the approved file
6. **Confirm** to user: "Approved [filename]. Routing to [skill] for execution."

### Operation 3: Reject Item

**Trigger**: User says "reject [filename]" with optional reason

**Instructions**:
1. **Find the item** in `Pending_Approval/` with `[AWAITING]_` prefix
2. **Remove** `[AWAITING]_` prefix, **add** `[REJECTED]_` prefix
3. **Append rejection reason** to the file:
   ```markdown
   ---
   ## Rejection
   - **Decision**: rejected
   - **Decided By**: user
   - **Decided At**: [YYYY-MM-DD HH:MM:SS]
   - **Reason**: [user-provided reason or "No reason given"]
   ```
4. **Move file** from `Pending_Approval/` to `Plans/`
5. **Log action** to `Logs/actions.log`:
   ```
   YYYY-MM-DD HH:MM:SS | REJECT | [filename] | REJECTED
   ```
6. **Confirm** to user: "Rejected [filename]. Item returned to Plans/ for revision."

### Operation 4: Batch Operations

**Trigger**: User says "approve all pending" or "reject all pending [reason]"

**Instructions**:
1. **List all** `[AWAITING]_*` files in `Pending_Approval/`
2. **Display list** to user:
   ```
   Found [N] items awaiting approval:
   1. [AWAITING]_reply_client.md (email, submitted 2h ago)
   2. [AWAITING]_linkedin_ai_trends.md (linkedin, submitted 30m ago)
   3. ...
   ```
3. **Confirm** with user: "Approve/reject all [N] items? (y/n)"
4. **If confirmed**, process each item sequentially using Operation 2 (approve) or Operation 3 (reject)
5. **Log each action individually** (one log entry per item)
6. **Report results**: "[N] items processed: [approved count] approved, [rejected count] rejected"

### Operation 5: Check Timeouts

**Trigger**: During dashboard update or daily briefing generation

**Instructions**:
1. **Scan** all `[AWAITING]_*` files in `Pending_Approval/`
2. **For each file**, read the "Submitted" timestamp from approval metadata
3. **Calculate age** in hours
4. **If age > 24 hours**, flag as overdue:
   - Log: `YYYY-MM-DD HH:MM:SS | TIMEOUT | [filename] | OVERDUE_[N]h`
   - Include in Dashboard approval queue with warning indicator
5. **Report overdue items**:
   ```
   ⚠️ Overdue approval items:
   - [filename] - [N] hours old - Action recommended
   ```

## STATE MACHINE

```
           submit
Plans/ ──────────────► Pending_Approval/[AWAITING]_*
  ▲                           │
  │                    ┌──────┴──────┐
  │                    │             │
  │                 approve       reject
  │                    │             │
  │                    ▼             │
  │  Pending_Approval/[APPROVED]_*  │
  │         │                       │
  │    execute skill                │
  │    ┌────┴────┐                  │
  │  success   fail                 │
  │    │         │                  │
  │    ▼         ▼                  │
  │  Done/   retry once             │
  │          ┌──┴──┐                │
  │        ok    fail               │
  │        │      │                 │
  │      Done/ Needs_Action/errors/ │
  │                                 │
  └─────────────────────────────────┘
        Plans/[REJECTED]_*
```

## EXAMPLES

### Example 1: Submit Email Draft for Approval
**Input**: User says "submit reply_client.md for approval"

**Process**:
1. Read `Plans/reply_client.md`
2. Detect type: contains TO, SUBJECT, BODY → email
3. Validate: all required fields present ✅
4. Add approval metadata with type=email, status=AWAITING
5. Rename to `[AWAITING]_reply_client.md`
6. Move to `Pending_Approval/[AWAITING]_reply_client.md`
7. Log: `2026-02-14 10:00:00 | SUBMIT | reply_client.md | AWAITING_APPROVAL`

**Output**: "Submitted reply_client.md for approval. Item is now in Pending_Approval/ awaiting your decision."

### Example 2: Approve Email and Route to Sender
**Input**: User says "approve reply_client"

**Process**:
1. Find `Pending_Approval/[AWAITING]_reply_client.md`
2. Rename to `[APPROVED]_reply_client.md`
3. Update metadata: status=APPROVED, decided_at=now
4. Log: `2026-02-14 10:05:00 | APPROVE | reply_client.md | APPROVED`
5. Route to email_sender skill

**Output**: "Approved reply_client.md. Routing to email_sender for execution."

### Example 3: Reject LinkedIn Post
**Input**: User says "reject linkedin_ai_trends because tone is too casual"

**Process**:
1. Find `Pending_Approval/[AWAITING]_linkedin_ai_trends.md`
2. Rename to `[REJECTED]_linkedin_ai_trends.md`
3. Append rejection reason: "tone is too casual"
4. Move to `Plans/[REJECTED]_linkedin_ai_trends.md`
5. Log: `2026-02-14 11:00:00 | REJECT | linkedin_ai_trends.md | REJECTED`

**Output**: "Rejected linkedin_ai_trends.md. Item returned to Plans/ for revision. Reason: tone is too casual"

### Example 4: Batch Approve
**Input**: User says "approve all pending"

**Process**:
1. List: 3 items found in Pending_Approval/
2. Display list to user
3. User confirms "yes"
4. Process each: approve + route to appropriate skill
5. Log: 3 individual APPROVE entries

**Output**: "3 items processed: 3 approved, 0 rejected"

## NOTES
- **NEVER bypass approval** — this skill is the ONLY path to external execution
- **Batch operations** still require user confirmation before processing
- **Expired approvals** (>24h) do NOT auto-execute — human must re-approve
- **Internal vault operations** (file moves, logging, dashboard updates) do NOT require approval
- **Log format**: `YYYY-MM-DD HH:MM:SS | ACTION | TARGET | STATUS [| EXTERNAL_ID]`
- **Security**: Never log credentials, API keys, or PII in approval metadata
- **Type detection**: When ambiguous, ask the user rather than guessing
