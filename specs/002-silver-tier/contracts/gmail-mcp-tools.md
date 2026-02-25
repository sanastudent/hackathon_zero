# Contract: Gmail MCP Server Tools

**Feature**: 002-silver-tier
**Date**: 2026-02-14
**MCP Server**: Gmail MCP (local)
**Authentication**: OAuth2 (credentials in `.env`)

---

## Tool 1: gmail_list_unread

**Purpose**: List unread messages in the user's Gmail inbox.

**Input**:
```json
{
  "max_results": 10
}
```

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| max_results | integer | No | 10 | Maximum messages to return (1-100) |

**Output**:
```json
{
  "messages": [
    {
      "id": "msg_abc123",
      "from": "john@example.com",
      "subject": "Partnership inquiry",
      "date": "2026-02-14T10:30:00Z",
      "snippet": "First 100 chars of body...",
      "has_attachments": true,
      "attachment_names": ["proposal.pdf"]
    }
  ],
  "total_unread": 5
}
```

**Errors**:
| Code | Description | Action |
|------|-------------|--------|
| AUTH_EXPIRED | OAuth token expired | Log error, alert user via Dashboard |
| RATE_LIMITED | Gmail API quota exceeded | Pause polling, retry after cooldown |
| CONNECTION_ERROR | Cannot reach Gmail API | Log error, pause watcher |

---

## Tool 2: gmail_get_message

**Purpose**: Get full message content by message ID.

**Input**:
```json
{
  "message_id": "msg_abc123"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| message_id | string | Yes | Gmail message ID |

**Output**:
```json
{
  "id": "msg_abc123",
  "from": "john@example.com",
  "to": "user@gmail.com",
  "subject": "Partnership inquiry",
  "date": "2026-02-14T10:30:00Z",
  "body_text": "Full plain-text body content...",
  "body_html": "<html>...</html>",
  "attachments": [
    {
      "filename": "proposal.pdf",
      "mime_type": "application/pdf",
      "size_bytes": 245760
    }
  ]
}
```

**Errors**:
| Code | Description | Action |
|------|-------------|--------|
| NOT_FOUND | Message ID does not exist | Log warning, skip |
| AUTH_EXPIRED | OAuth token expired | Log error, alert user |

---

## Tool 3: gmail_send_message

**Purpose**: Send an email message via the user's Gmail account.

**Input**:
```json
{
  "to": "recipient@example.com",
  "subject": "Re: Partnership inquiry",
  "body": "Plain text email body content..."
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| to | string | Yes | Recipient email address |
| subject | string | Yes | Email subject line |
| body | string | Yes | Plain text email body |

**Output**:
```json
{
  "success": true,
  "message_id": "msg_xyz789",
  "thread_id": "thread_abc"
}
```

**Errors**:
| Code | Description | Action |
|------|-------------|--------|
| INVALID_RECIPIENT | Email address invalid | Move to Needs_Action/errors/, notify user |
| AUTH_EXPIRED | OAuth token expired | Retry once after 60s, then escalate |
| SEND_FAILED | Gmail rejected the send | Log error, move to Needs_Action/errors/ |
| RATE_LIMITED | Sending quota exceeded | Retry once after 60s, then escalate |

**Safety**: This tool MUST only be called by `email_sender` skill AFTER approval_processor has marked the item `[APPROVED]`. Direct calls are prohibited.

---

## Tool 4: gmail_mark_read

**Purpose**: Mark a message as read in Gmail.

**Input**:
```json
{
  "message_id": "msg_abc123"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| message_id | string | Yes | Gmail message ID to mark as read |

**Output**:
```json
{
  "success": true
}
```

**Errors**:
| Code | Description | Action |
|------|-------------|--------|
| NOT_FOUND | Message ID does not exist | Log warning, continue |
| AUTH_EXPIRED | OAuth token expired | Log error, alert user |

---

## MCP Configuration

```json
{
  "mcpServers": {
    "gmail": {
      "command": "npx",
      "args": ["-y", "@anthropic/gmail-mcp-server"],
      "env": {
        "GMAIL_CLIENT_ID": "${GMAIL_CLIENT_ID}",
        "GMAIL_CLIENT_SECRET": "${GMAIL_CLIENT_SECRET}",
        "GMAIL_REFRESH_TOKEN": "${GMAIL_REFRESH_TOKEN}"
      }
    }
  }
}
```

**Note**: Actual MCP server package may vary. The interface above is the contract that ANY Gmail MCP server must satisfy for Silver Tier compatibility.
