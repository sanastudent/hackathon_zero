# Contract: email_draft_responder

**Skill Name**: email_draft_responder
**Version**: 1.0.0
**Date**: 2026-02-14
**Status**: Active (Bronze Tier)

## Purpose

Generate professional email reply drafts from incoming email files, following Company Handbook tone guidelines and ensuring all questions are addressed.

## Input Contract

### Type
Email file in markdown format

### Location
`Needs_Action/email_*.md`

### Required Fields
```markdown
FROM: [email address]
SUBJECT: [string]
DATE: [YYYY-MM-DD]

[email body content]
```

### Optional Fields
```markdown
PRIORITY: [HIGH|MEDIUM|LOW]
```

### Validation Rules
- FROM must be valid email address format (contains @ and domain)
- SUBJECT must not be empty
- DATE must be YYYY-MM-DD format
- Body content must be present (non-empty)

### Example Input
```markdown
FROM: john.smith@example.com
SUBJECT: Question about your services
DATE: 2026-02-14

Hi there,

I came across your profile and I'm interested in learning more about the services you offer. Specifically, I'd like to know:

1. What are your rates for consulting work?
2. What's your typical turnaround time?
3. Do you have availability in the next 2 weeks?

Looking forward to hearing from you.

Best regards,
John Smith
CEO, Example Corp
```

## Output Contract

### Type
Draft email reply

### Location
`Plans/YYYYMMDD_reply_[subject-slug].md`

### Structure
```markdown
# Email Reply Draft

## Original Email
**FROM**: [sender]
**SUBJECT**: [subject]
**DATE**: [date]

---

> [quoted original]

---

## Drafted Response

[professional reply text]

## Review Checklist
- [ ] Tone appropriate for relationship
- [ ] All questions answered
- [ ] Next steps clear
- [ ] No typos/grammar issues
- [ ] Attachments mentioned (if needed)

## Actions Required Before Sending
- [ ] [CRITICAL] [customizations needed]

## Notes
- **Priority**: [level]
- **Sender Type**: [Client/Vendor/Partner]
```

### Guarantees
1. All questions from original email will be addressed in drafted response
2. Tone will match sender relationship per Company_Handbook.md
3. Review checklist will include minimum 5 items
4. No automatic sending (human approval required)
5. All actions logged to Logs/actions.log

### Example Output
```markdown
# Email Reply Draft

## Original Email
**FROM**: john.smith@example.com
**SUBJECT**: Question about your services
**DATE**: 2026-02-14

---

> Hi there,
>
> I came across your profile and I'm interested in learning more about the services you offer. Specifically, I'd like to know:
>
> 1. What are your rates for consulting work?
> 2. What's your typical turnaround time?
> 3. Do you have availability in the next 2 weeks?

---

## Drafted Response

Hi John,

Thanks for reaching out! I appreciate your interest in my consulting services.

To answer your questions:

**1. Rates**: My consulting rate is [YOUR RATE - e.g., $150/hour]. I'm flexible on engagement structure depending on scope.

**2. Turnaround Time**: For most projects, I aim for 1-2 week delivery for initial deliverables.

**3. Availability**: Yes, I have availability in the next 2 weeks and would be happy to start discussions immediately.

I'd love to learn more about what you're looking to accomplish at Example Corp. Would you be open to a 30-minute intro call early next week?

Best regards,
[Your Name]

## Review Checklist
- [ ] Tone appropriate for client relationship
- [ ] All 3 questions answered
- [ ] Next steps clear (30-min call)
- [ ] No typos/grammar issues
- [ ] Rate information accurate

## Actions Required Before Sending
- [ ] **CRITICAL**: Replace [YOUR RATE] with actual consulting rate
- [ ] **CRITICAL**: Replace [Your Name] with signature
- [ ] Verify availability for next 2 weeks
- [ ] Prepare calendar link or suggest times

## Notes
- **Priority**: MEDIUM
- **Sender Type**: Client (CEO inquiry - high-value lead)
- **Company Handbook Reference**: Client Inquiry Response template (Section 1)
```

## Error Handling

### Scenario 1: Missing Required Field
**Condition**: FROM, SUBJECT, or DATE field missing
**Action**:
- Log error to Logs/actions.log
- Move file to Needs_Action/errors/
- Create error report with missing fields listed

### Scenario 2: Company_Handbook.md Missing
**Condition**: Cannot find Company_Handbook.md file
**Action**:
- Log warning to Logs/actions.log
- Use default professional tone template from skill definition
- Proceed with draft generation

### Scenario 3: Unclear Tone/Relationship
**Condition**: Cannot determine sender type (client/vendor/partner)
**Action**:
- Default to formal professional tone
- Add note in draft: "Tone: Defaulted to formal professional (sender relationship unclear)"
- Proceed with draft generation

## Performance Requirements

**Response Time**: < 30 seconds to generate draft
**Success Rate**: 100% for valid email files
**Accuracy**: 100% of questions from original must be addressed

## Security Requirements

- MUST NOT send email automatically (FR-012)
- MUST require human approval before sending (FR-048)
- MUST log all actions to Logs/actions.log (FR-003)
- MUST NOT access credentials or .env files (FR-044)
- MUST use default tone if Company_Handbook.md unavailable

## Dependencies

### Required Files
- Company_Handbook.md (optional - will use defaults if missing)
- Input email file in Needs_Action/

### Required Folders
- Needs_Action/ (read)
- Plans/ (write)
- Logs/ (append)

### Skills Invoked
None (leaf skill - does not invoke other skills)

## Bronze Tier Constraints

- ✅ Human-in-the-loop: All drafts require review
- ✅ No external API calls
- ✅ No credential access
- ✅ Audit logging enabled
- ✅ Dry-run mode (drafts only, no sends)

## Version History

| Version | Date | Changes |
| ------- | ---- | ------- |
| 1.0.0 | 2026-02-14 | Initial contract for Bronze Tier |

## Related Contracts

- None (Bronze Tier standalone skill)
- Future: May integrate with email_sender skill (Silver Tier)

---

**Contract Owner**: Bronze Tier AI Employee System
**Last Reviewed**: 2026-02-14
**Status**: ✅ Active and Operational
