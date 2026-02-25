# WhatsApp Message Handler

## PURPOSE
Handle incoming WhatsApp messages detected by the watcher, draft context-aware responses based on keyword matches and message content, and create approval requests for sending replies. All outgoing messages MUST go through approval_processor before being sent via the WhatsApp MCP server.

**Constitution Compliance**: Principle I (Human-in-the-Loop) — NEVER send a WhatsApp message without `[APPROVED]` status. Principle II (MCP-First) — ALL sends via `send_message` WhatsApp MCP tool.

## INPUT
- **WhatsApp message file** from `Needs_Action/whatsapp_*.md`
- File contains:
  - **From**: Contact name
  - **Keyword Match**: Which keyword triggered detection
  - **Timestamp**: When the message was received
  - **Message**: Full message text

## OUTPUT
- **Draft response** saved to `Plans/whatsapp_reply_[contact-slug].md`
- Draft includes TO (contact), MESSAGE (response text), and approval metadata
- Response ready for submission to approval_processor

## INSTRUCTIONS

### Step 1: Read and Analyze the Message
1. **Read the file** from `Needs_Action/whatsapp_*.md`
2. **Extract metadata**: From, Keyword Match, Timestamp, Message text
3. **Identify message intent** based on keyword and content:
   - `invoice` → Client asking about invoice/billing
   - `payment` → Payment-related inquiry or confirmation
   - `urgent` → Time-sensitive request requiring priority handling
   - `help` → Support request or question
   - `pricing` → Pricing inquiry for products/services

### Step 2: Draft a Response
1. **Generate a professional response** appropriate to the keyword/intent:
   - Keep tone professional but conversational (WhatsApp is less formal than email)
   - Be concise — WhatsApp messages should be shorter than emails
   - Acknowledge the topic explicitly
   - Provide helpful next steps or information
   - If the request is unclear, ask a specific clarifying question
2. **Response guidelines by keyword**:
   - **invoice**: Acknowledge receipt, confirm you'll check the invoice status, provide timeline
   - **payment**: Confirm payment details, note next steps, include relevant reference numbers
   - **urgent**: Acknowledge urgency, confirm you're prioritizing, provide expected response time
   - **help**: Ask clarifying questions if needed, provide immediate guidance where possible
   - **pricing**: Acknowledge interest, provide high-level info, offer to send detailed pricing
3. **Character limit**: Keep responses under 1000 characters (WhatsApp best practice)

### Step 3: Create Draft File
1. **Save draft** to `Plans/whatsapp_reply_[contact-slug].md` with structure:

```markdown
# WhatsApp Reply Draft

## Recipient
- **TO**: [contact name]
- **Type**: whatsapp
- **In Response To**: [original message file]
- **Keyword**: [matched keyword]

## Message
[Draft response text — under 1000 characters]

## Context
- **Original Message**: [brief summary of incoming message]
- **Intent**: [invoice/payment/urgent/help/pricing]
- **Priority**: [normal/high based on keyword]
```

2. **Log action**: `DRAFT | whatsapp_reply_[contact].md | SUCCESS`

### Step 4: Notify User for Review
1. **Inform the user** the draft is ready for review
2. **Suggest next step**: "Submit for approval with: Use approval_processor to submit whatsapp_reply_[contact].md"
3. Once approved, the approval_processor routes to the WhatsApp MCP `send_message` tool

## ERROR HANDLING

### Unclear Message
If the incoming message is too vague to draft a meaningful response:
1. Move file to `Needs_Action/errors/ERROR_whatsapp_[contact].md`
2. Include in the error file:
   ```markdown
   ## Clarification Needed
   - **Issue**: WhatsApp message too vague for automated response
   - **From**: [contact]
   - **Original Message**: [message text]
   - **Suggestion**: Review the message manually and draft a response
   ```
3. Log: `DRAFT | whatsapp_[contact].md | FAIL | error:unclear_message`

### Missing Fields
If required metadata (From, Message) is missing:
1. Move to `Needs_Action/errors/` with error details
2. Log: `DRAFT | whatsapp_[contact].md | FAIL | error:missing_fields`

## APPROVAL FLOW

After drafting:
```
Needs_Action/whatsapp_[contact].md  (incoming message)
    ↓ (whatsapp_message_handler: draft)
Plans/whatsapp_reply_[contact].md   (draft response)
    ↓ (approval_processor: submit)
Pending_Approval/[AWAITING]_whatsapp_reply_[contact].md
    ↓ (approval_processor: approve)
Pending_Approval/[APPROVED]_whatsapp_reply_[contact].md
    ↓ (WhatsApp MCP: send_message)
Done/[SENT]_whatsapp_reply_[contact].md
```

All transitions logged to `Logs/actions.log` with `SEND | WhatsApp:[contact] | SUCCESS` format.

## NOTES
- WhatsApp responses should be more concise than email responses
- Use the Company_Handbook.md for tone and policy reference
- Urgent keyword messages should be flagged as high priority in the draft
- Never include sensitive information (pricing specifics, account numbers) without approval
- The WhatsApp MCP server uses Playwright for browser automation — session must be active
