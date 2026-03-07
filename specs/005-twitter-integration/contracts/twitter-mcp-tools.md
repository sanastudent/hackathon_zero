# MCP Tool Contracts: Twitter/X MCP Server

**Feature**: 005-twitter-integration
**Server name**: `twitter` (as registered in `.mcp.json`)
**Server file**: `.claude/twitter_mcp.py`
**Date**: 2026-03-04

---

## Overview

The Twitter MCP server exposes five tools over stdio JSON-RPC (FastMCP pattern). All tools follow the project convention: logging to stderr + `Logs/actions.log`, credentials from `.env`, never printing credentials.

---

## Tool 1: `twitter_check_status`

**Purpose**: Verify Twitter credentials are configured and working. Returns account info. Safe to call any time (read-only, minimal rate limit cost).

### Input Parameters

None.

### Output

```json
{
  "status": "ok | credentials_error | rate_limited | api_error",
  "credentials_configured": true,
  "handle": "@username",
  "user_id": "1234567890",
  "mention_polling_available": true,
  "server": "twitter_mcp",
  "timestamp": "2026-03-04T10:00:00"
}
```

### Error Outputs

```json
{ "status": "credentials_error", "credentials_configured": false, "detail": "TWITTER_API_KEY not set" }
{ "status": "api_error", "credentials_configured": true, "detail": "Auth failed: 401 Unauthorized" }
```

### Log Entry

`HEALTH | TwitterMCP | ok | handle:@username`

---

## Tool 2: `twitter_post`

**Purpose**: Post a tweet (with optional image) to the authenticated Twitter/X account. This is the primary publishing tool called by the `twitter_poster` skill Mode 2.

**Approval gate**: This tool MUST only be called after the approval workflow has confirmed the `[APPROVED]_` file prefix. The tool itself does not check approval status — that check is the responsibility of the calling skill.

### Input Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `text` | string | Yes | Tweet text. Must be ≤280 characters. |
| `media_path` | string | No | Absolute or relative path to image file. `None` or `""` for text-only tweet. |

### Validation (performed inside tool)

1. `text` length ≤ 280 characters — if exceeded: return `VALIDATION_ERROR`
2. If `media_path` is non-empty: file MUST exist on disk — if missing: return `IMAGE_MISSING`
3. `text` must not be empty — if empty: return `VALIDATION_ERROR`

### Output (success)

```json
{
  "success": true,
  "tweet_id": "1234567890",
  "tweet_url": "https://twitter.com/username/status/1234567890",
  "handle": "@username"
}
```

### Output (failure)

```json
{
  "success": false,
  "error": "AUTH_INVALID | IMAGE_MISSING | VALIDATION_ERROR | RATE_LIMITED | API_ERROR | CONNECTION_ERROR",
  "detail": "human-readable error description"
}
```

### Log Entries

- Attempt: `TWEET | filename | ATTEMPT | chars:142,has_media:false`
- Success: `TWEET | filename | SUCCESS | url:https://twitter.com/user/status/123`
- Failure: `TWEET | filename | FAIL | error:RATE_LIMITED`

---

## Tool 3: `twitter_timeline`

**Purpose**: Retrieve the authenticated user's recent tweets. Used for dashboard display and content review.

### Input Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `count` | integer | No | Number of tweets to return. Range: 1–100. Default: `10`. |

### Output (success)

```json
{
  "tweets": [
    {
      "id": "1234567890",
      "text": "Tweet text here...",
      "created_at": "2026-03-04T09:00:00Z",
      "like_count": 5,
      "retweet_count": 2,
      "url": "https://twitter.com/username/status/1234567890"
    }
  ],
  "count": 10,
  "handle": "@username"
}
```

### Output (failure)

```json
{
  "tweets": [],
  "error": "AUTH_INVALID | RATE_LIMITED | API_ERROR",
  "detail": "human-readable description"
}
```

### Note on tier restrictions

On Free tier, timeline reads may return empty results or `403 Forbidden`. The tool returns a `TIER_RESTRICTED` error code in that case rather than failing silently.

---

## Tool 4: `twitter_search`

**Purpose**: Search recent tweets matching a query string. Used for monitoring brand mentions, competitors, or trending topics.

### Input Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `query` | string | Yes | Twitter search query (same syntax as Twitter search bar). Example: `"AI automation lang:en"`. |
| `count` | integer | No | Number of results to return. Range: 1–100. Default: `5`. |

### Output (success)

```json
{
  "tweets": [
    {
      "id": "1234567890",
      "text": "Tweet text matching query...",
      "author_id": "987654321",
      "author_username": "someuser",
      "created_at": "2026-03-04T08:30:00Z",
      "url": "https://twitter.com/someuser/status/1234567890"
    }
  ],
  "query": "AI automation lang:en",
  "count": 5
}
```

### Output (failure / tier restriction)

```json
{
  "tweets": [],
  "error": "TIER_RESTRICTED | AUTH_INVALID | RATE_LIMITED | API_ERROR",
  "detail": "Search requires Basic tier or higher"
}
```

### Note on tier restrictions

Search recent tweets requires Basic tier ($100/month) on API v2. On Free tier, returns `TIER_RESTRICTED`. The tool gracefully returns an empty list with the error code.

---

## Tool 5: `twitter_get_mentions`

**Purpose**: Retrieve recent mentions of the authenticated account. Used by the watcher for mention monitoring. Returns only new mentions since the last poll (`since_id`).

### Input Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `count` | integer | No | Max mentions to return. Range: 1–100. Default: `10`. |
| `since_id` | string | No | Only return mentions newer than this tweet ID. Default: `None` (returns most recent `count` mentions). |

### Output (success)

```json
{
  "mentions": [
    {
      "id": "1234567890",
      "text": "@yourhandle love your posts!",
      "from_handle": "@follower",
      "from_user_id": "987654321",
      "created_at": "2026-03-04T08:00:00Z",
      "url": "https://twitter.com/follower/status/1234567890"
    }
  ],
  "count": 1,
  "newest_id": "1234567890"
}
```

### Output (tier restricted)

```json
{
  "mentions": [],
  "error": "TIER_RESTRICTED",
  "detail": "Mention timeline requires Basic tier or higher. Set TWITTER_MENTION_POLLING=false to disable."
}
```

---

## Error Code Reference

| Code | HTTP | Meaning | Recovery Action |
|------|------|---------|-----------------|
| `AUTH_INVALID` | 401 | Credentials rejected by Twitter | Alert user, halt operations |
| `AUTH_FORBIDDEN` | 403 | App lacks permission for this action | Alert user, check app permissions |
| `VALIDATION_ERROR` | — | Tweet exceeds 280 chars or empty | Rename file `[VALIDATION_ERROR]_` |
| `IMAGE_MISSING` | — | Specified image file not on disk | Rename file `[IMAGE_MISSING]_` |
| `RATE_LIMITED` | 429 | API rate limit exceeded | Defer to next polling cycle |
| `TIER_RESTRICTED` | 403 | Operation requires higher API tier | Log warning, disable polling |
| `NOT_FOUND` | 404 | Resource not found | Log, escalate |
| `API_ERROR` | 5xx | Twitter server error | Retry once after 60s |
| `CONNECTION_ERROR` | — | Network/timeout error | Retry once after 60s |

---

## MCP Registration (`.mcp.json` entry)

```json
"twitter": {
  "command": "python",
  "args": [".claude/twitter_mcp.py"],
  "env": {
    "PYTHONUNBUFFERED": "1",
    "TWITTER_MENTION_POLLING": "false"
  }
}
```

## Environment Variables Required in `.env`

```
TWITTER_API_KEY=your_api_key_here
TWITTER_API_SECRET=your_api_secret_here
TWITTER_ACCESS_TOKEN=your_access_token_here
TWITTER_ACCESS_SECRET=your_access_secret_here
```
