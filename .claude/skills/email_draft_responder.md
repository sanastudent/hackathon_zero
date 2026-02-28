# Email Draft Responder

## PURPOSE
Read email from Needs_Action/ and draft professional reply based on content, sender, and Company Handbook guidelines.

## INPUT
- **Email file** located in `Needs_Action/` folder
- File format: Markdown with metadata
  ```
  FROM: sender@example.com
  SUBJECT: [subject line]
  DATE: YYYY-MM-DD

  [Email body content]
  ```

## OUTPUT
- **Draft reply** saved to `Plans/` folder
- Filename: `[YYYYMMDD]_reply_[subject-slug].md`
- Contains:
  - Original email context
  - Drafted response
  - Checklist for human review
  - Approval instructions

## INSTRUCTIONS

1. **Read the email file** from `Needs_Action/`
2. **Extract metadata**: FROM, SUBJECT, DATE, body content
3. **Consult Company_Handbook.md** for:
   - Communication tone guidelines
   - Common response templates
   - Escalation criteria
4. **Draft professional response**:
   - Match tone to sender relationship (client/colleague/vendor)
   - Address all questions/requests
   - Be concise and actionable
   - Include next steps if applicable
5. **Create reply file** in `Plans/` with structure:
   ```markdown
   # Email Reply Draft

   ## Original Email
   FROM: [sender]
   SUBJECT: [subject]
   DATE: [date]

   [quoted original]

   ## Drafted Response

   [your drafted reply]

   ## Review Checklist
   - [ ] Tone appropriate for relationship
   - [ ] All questions answered
   - [ ] Next steps clear
   - [ ] No typos/grammar issues
   - [ ] Attachments mentioned (if needed)

   ## Actions
   - [ ] Approve and send
   - [ ] Edit and revise
   - [ ] Escalate to human
   ```
6. **Log action** to `Logs/actions.log`

## EXAMPLES

### Example 1: Client Inquiry
**Input** (`Needs_Action/email_client_pricing.md`):
```
FROM: john@clientco.com
SUBJECT: Pricing question for Q1 project
DATE: 2026-02-14

Hi,

Can you send me the pricing breakdown for the Q1 project we discussed?

Thanks,
John
```

**Output** (`Plans/20260214_reply_pricing_q1_project.md`):
```markdown
# Email Reply Draft

## Original Email
FROM: john@clientco.com
SUBJECT: Pricing question for Q1 project
DATE: 2026-02-14

> Can you send me the pricing breakdown for the Q1 project we discussed?

## Drafted Response

Hi John,

Thanks for reaching out. I'd be happy to provide the pricing breakdown for the Q1 project.

Based on our discussion, here's the overview:
- Phase 1 (Discovery): $X,XXX
- Phase 2 (Implementation): $X,XXX
- Phase 3 (Testing): $X,XXX

I'll send the detailed breakdown document within the next 2 hours. Would you like to schedule a call to walk through it?

Best regards,
[Your name]

## Review Checklist
- [ ] Tone appropriate for client relationship
- [ ] Pricing information ready to share
- [ ] Timeline commitment realistic (2 hours)
- [ ] Call offer appropriate
- [ ] No typos/grammar issues

## Actions
- [ ] Approve and send
- [ ] Edit pricing amounts before sending
- [ ] Attach pricing document before sending
```

### Example 2: Internal Update Request
**Input** (`Needs_Action/email_team_status.md`):
```
FROM: sarah@company.com
SUBJECT: Status update needed
DATE: 2026-02-14

Hey, need a quick status update on the API integration. Where are we?
```

**Output** (`Plans/20260214_reply_status_api_integration.md`):
```markdown
# Email Reply Draft

## Original Email
FROM: sarah@company.com
SUBJECT: Status update needed
DATE: 2026-02-14

> Need a quick status update on the API integration. Where are we?

## Drafted Response

Hi Sarah,

Quick update on API integration:

✅ Completed:
- Authentication flow
- Core endpoints (GET, POST)
- Error handling

🚧 In Progress:
- Rate limiting implementation (80% done, finishing today)
- Documentation

📅 Next:
- Testing suite (starting tomorrow)
- Deployment to staging (Monday)

On track for end-of-week milestone. Let me know if you need more detail.

Cheers,
[Your name]

## Review Checklist
- [ ] Status accurate and current
- [ ] Timeline commitments realistic
- [ ] Informal tone matches internal culture
- [ ] Next steps clear

## Actions
- [ ] Approve and send
- [ ] Update percentages/dates if needed
- [ ] Add more detail if escalation needed
```

## NOTES
- **Never send automatically** - always create draft for human approval
- **Check Company_Handbook.md** for company-specific guidelines
- **Escalate urgent/sensitive emails** to `Needs_Action/errors/` with [URGENT] flag
- **Respect tone**: clients = formal, team = casual (per handbook)
- **Security**: Never include credentials, API keys, or sensitive data in drafts
