# Email Sender

## PURPOSE
Send approved email drafts through the user's Gmail account via the Gmail MCP server. This skill executes ONLY after the approval_processor has marked an email as `[APPROVED]`. It is the execution endpoint for email-type approvals.

**Constitution Compliance**: Principle I (Human-in-the-Loop) — NEVER send without `[APPROVED]` status. Principle II (MCP-First) — ALL sends via `gmail_send_message` MCP tool.

## INPUT
- **Approved email file** from `Pending_Approval/[APPROVED]_*.md` with type=email
- File MUST contain:
  - **TO**: Recipient email address
  - **SUBJECT**: Email subject line
  - **BODY**: Email body content
- File MUST have approval metadata with Status=APPROVED

## OUTPUT
- **On success**: File moved to `Done/[SENT]_*.md` with send timestamp and message ID
- **On failure**: File moved to `Needs_Action/errors/ERROR_*.md` with error details
- **On retry failure**: File moved back to `Pending_Approval/[RETRY_FAILED]_*.md`
- **All actions** logged to `Logs/actions.log` with extended format

## INSTRUCTIONS

### Step 1: Validate Approval Status
1. **Read the file** from `Pending_Approval/`
2. **Verify** the filename starts with `[APPROVED]_`
3. **Verify** the Approval Metadata section shows Status=APPROVED
4. **If not approved**: STOP immediately. Log: `SECURITY | [filename] | REJECTED - Not approved`
   - This is a critical safety check — NEVER proceed without verification

### Step 2: Extract Email Fields
1. **Parse the file** for TO, SUBJECT, and BODY fields
2. **Validate** all three fields are present and non-empty:
   - **TO**: Must be a valid email format (contains @ and domain)
   - **SUBJECT**: Must be non-empty
   - **BODY**: Must be non-empty
3. **If validation fails**: Move file to `Needs_Action/errors/ERROR_[filename].md` with:
   ```markdown
   ## Error Report
   - **Error**: Missing required email fields
   - **Missing**: [list of missing fields]
   - **Action Required**: Add missing fields and re-submit for approval
   ```
   Log: `SEND | [filename] | FAIL | error:missing_fields`

### Step 3: Send Email via Gmail MCP
1. **Call** the `gmail_send_message` MCP tool with:
   - `to`: extracted TO field
   - `subject`: extracted SUBJECT field
   - `body`: extracted BODY field (plain text)
2. **On success**:
   - Capture the returned `message_id`
   - Log: `YYYY-MM-DD HH:MM:SS | SEND | [filename] | SUCCESS | msg_id:[message_id]`
   - Proceed to Step 4 (Success)
3. **On failure**:
   - Log: `YYYY-MM-DD HH:MM:SS | SEND | [filename] | FAIL | error:[error_description]`
   - Proceed to Step 5 (Retry)

### Step 4: Handle Success
1. **Add send confirmation** to the file:
   ```markdown
   ## Send Confirmation
   - **Sent At**: [YYYY-MM-DD HH:MM:SS]
   - **Message ID**: [gmail_message_id]
   - **Recipient**: [TO address]
   - **Status**: SENT
   ```
2. **Rename** file: change `[APPROVED]_` prefix to `[SENT]_`
3. **Move** file from `Pending_Approval/` to `Done/`
4. **Confirm** to user: "Email sent successfully to [TO]. Message ID: [id]. File moved to Done/."

### Step 5: Handle Failure — Retry Once
1. **Wait 60 seconds** before retry
2. **Log**: `YYYY-MM-DD HH:MM:SS | RETRY | [filename] | RETRYING`
3. **Call** `gmail_send_message` again with the same parameters
4. **If retry succeeds**: Proceed to Step 4 (Success)
5. **If retry fails**:
   - Log: `YYYY-MM-DD HH:MM:SS | RETRY | [filename] | FAIL | error:[error_description]`
   - Log: `YYYY-MM-DD HH:MM:SS | ESCALATE | [filename] | NEEDS_HUMAN_REVIEW`
   - **Determine failure type**:
     - **Invalid recipient** (permanent failure): Move to `Needs_Action/errors/ERROR_[filename].md`
     - **Connection/auth error** (transient failure): Rename to `[RETRY_FAILED]_` prefix, keep in `Pending_Approval/`
   - **Add error report** to the file:
     ```markdown
     ## Error Report
     - **Error**: [error description]
     - **First Attempt**: [timestamp]
     - **Retry Attempt**: [timestamp]
     - **Action Required**: [specific guidance based on error type]
     ```
   - **Alert user**: "Email send failed after retry. [Error details]. Item requires human review."

## EXAMPLES

### Example 1: Successful Send
**Input**: `Pending_Approval/[APPROVED]_reply_client.md`
```
TO: john@clientco.com
SUBJECT: Re: Pricing question
BODY: Hi John, here's the pricing breakdown...
```

**Process**:
1. Validate: [APPROVED] status ✅, TO/SUBJECT/BODY present ✅
2. Call `gmail_send_message(to="john@clientco.com", subject="Re: Pricing question", body="Hi John...")`
3. Response: `{ "success": true, "message_id": "msg_abc123" }`
4. Log: `2026-02-14 14:15:00 | SEND | reply_client.md | SUCCESS | msg_id:msg_abc123`
5. Move to `Done/[SENT]_reply_client.md`

### Example 2: Invalid Recipient
**Input**: `Pending_Approval/[APPROVED]_reply_invalid.md`
```
TO: not-an-email
SUBJECT: Test
BODY: Test body
```

**Process**:
1. Validate: [APPROVED] status ✅, TO format ❌
2. Move to `Needs_Action/errors/ERROR_reply_invalid.md`
3. Log: `2026-02-14 14:20:00 | SEND | reply_invalid.md | FAIL | error:invalid_recipient`

### Example 3: Connection Failure with Retry
**Input**: `Pending_Approval/[APPROVED]_reply_vendor.md`

**Process**:
1. Validate: all checks pass ✅
2. Call `gmail_send_message` → fails (CONNECTION_ERROR)
3. Log: `2026-02-14 14:25:00 | SEND | reply_vendor.md | FAIL | error:connection_error`
4. Wait 60 seconds
5. Log: `2026-02-14 14:26:00 | RETRY | reply_vendor.md | RETRYING`
6. Call `gmail_send_message` again → fails (CONNECTION_ERROR)
7. Log: `2026-02-14 14:26:00 | RETRY | reply_vendor.md | FAIL | error:connection_error`
8. Log: `2026-02-14 14:26:00 | ESCALATE | reply_vendor.md | NEEDS_HUMAN_REVIEW`
9. Rename to `[RETRY_FAILED]_reply_vendor.md`, keep in Pending_Approval/
10. Alert user

## NOTES
- **NEVER send without [APPROVED] status** — this is a non-negotiable safety requirement
- **Retry exactly once** — no infinite loops, no additional retries beyond one
- **Log every action** — success, failure, retry, escalation all logged with external IDs
- **Sanitize logs** — never log email body content or credentials in actions.log
- **MCP tool only** — all sends via `gmail_send_message`, no direct API calls
- **Error classification**: Invalid recipient = permanent (errors/), Connection error = transient (retry_failed)
- **Security**: Verify TO field does not contain multiple recipients or injection attempts
