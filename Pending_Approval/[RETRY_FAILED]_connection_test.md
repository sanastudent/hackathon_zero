# Email Reply Draft - Connection Retry Test

TO: vendor@supplies.com
SUBJECT: Re: Supply chain timeline
BODY: Thanks for the update. We'll adjust our schedule accordingly.

---
## Approval Metadata
- **Type**: email
- **Submitted**: 2026-02-14 15:15:00
- **Status**: RETRY_FAILED
- **Target Skill**: email_sender

## Approval Decision
- **Decision**: approved
- **Decided By**: user
- **Decided At**: 2026-02-14 15:16:00

## Error Report
- **Error**: Gmail connection unavailable (CONNECTION_ERROR)
- **First Attempt**: 2026-02-14 15:17:00 - FAIL
- **Retry Attempt**: 2026-02-14 15:18:00 - FAIL (after 60s wait)
- **Action Required**: Check Gmail MCP server connection. Re-approve to retry.
