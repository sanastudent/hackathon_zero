# Contract: LinkedIn MCP Server Tools

**Feature**: 002-silver-tier
**Date**: 2026-02-14
**MCP Server**: Custom FastMCP LinkedIn Server (local)
**Authentication**: OAuth2 (credentials in `.env`)
**API**: LinkedIn "Share on LinkedIn" REST API

---

## Tool 1: linkedin_create_post

**Purpose**: Publish a text post to the authenticated user's LinkedIn profile.

**Input**:
```json
{
  "content": "Exciting developments in AI automation...\n\n#AI #Automation #Productivity",
  "visibility": "PUBLIC"
}
```

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| content | string | Yes | — | Post text content (max 3000 chars) |
| visibility | string | No | "PUBLIC" | Post visibility: "PUBLIC" or "CONNECTIONS" |

**Output**:
```json
{
  "success": true,
  "post_id": "urn:li:share:7012345678901234567",
  "post_url": "https://www.linkedin.com/feed/update/urn:li:share:7012345678901234567"
}
```

**Errors**:
| Code | Description | Action |
|------|-------------|--------|
| CONTENT_TOO_LONG | Post exceeds 3000 characters | Reject before posting, return to user |
| AUTH_EXPIRED | OAuth token expired (60-day lifecycle) | Log error, alert user, update Dashboard |
| RATE_LIMITED | LinkedIn API rate limit hit | Log with retry-after time, move to Pending_Approval/ with [RATE_LIMITED] |
| POST_FAILED | LinkedIn rejected the post | Log error, move to Needs_Action/errors/ |

**Safety**: This tool MUST only be called by `linkedin_poster` skill AFTER approval_processor has marked the item `[APPROVED]`. Direct calls are prohibited.

**Validation** (pre-send):
- Content MUST be non-empty
- Content MUST be ≤ 3000 characters
- Content MUST NOT contain credentials or PII (sanitization check)

---

## Tool 2: linkedin_get_profile

**Purpose**: Get the authenticated user's LinkedIn profile info (needed for post author URN).

**Input**:
```json
{}
```

No parameters required.

**Output**:
```json
{
  "id": "abc123XYZ",
  "urn": "urn:li:person:abc123XYZ",
  "name": "User Name",
  "headline": "Professional headline"
}
```

**Errors**:
| Code | Description | Action |
|------|-------------|--------|
| AUTH_EXPIRED | OAuth token expired | Log error, alert user |
| CONNECTION_ERROR | Cannot reach LinkedIn API | Log error, update Dashboard status |

---

## MCP Configuration

```json
{
  "mcpServers": {
    "linkedin": {
      "command": "python",
      "args": ["-m", "linkedin_mcp_server"],
      "env": {
        "LINKEDIN_CLIENT_ID": "${LINKEDIN_CLIENT_ID}",
        "LINKEDIN_CLIENT_SECRET": "${LINKEDIN_CLIENT_SECRET}",
        "LINKEDIN_ACCESS_TOKEN": "${LINKEDIN_ACCESS_TOKEN}"
      }
    }
  }
}
```

## LinkedIn API Details

**Endpoint**: `POST https://api.linkedin.com/rest/posts`
**Headers**:
- `Authorization: Bearer {access_token}`
- `LinkedIn-Version: 202401`
- `Content-Type: application/json`

**Request Body**:
```json
{
  "author": "urn:li:person:{user_id}",
  "commentary": "{post_content}",
  "visibility": "PUBLIC",
  "distribution": {
    "feedDistribution": "MAIN_FEED"
  },
  "lifecycleState": "PUBLISHED"
}
```

**Note**: Text-only posts in Silver Tier. Image/video/document posts require Marketing API partner approval (OOS-005).
