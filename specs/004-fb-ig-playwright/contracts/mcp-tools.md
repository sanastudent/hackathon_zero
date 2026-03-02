# MCP Tool Contracts: Facebook & Instagram Playwright Integration

**Phase 1 output** — defines all MCP tool signatures, inputs, outputs, and error taxonomy

---

## Facebook MCP Server (`facebook_mcp.py`)

### Tool: `facebook_login`

**Purpose**: Initialize Playwright browser, navigate to Facebook, and wait for the user to complete manual login. Saves session after login.

**Input**: _(no parameters)_

**Output**:
```json
{
  "status": "logged_in | already_logged_in | login_pending | error",
  "session_saved": true,
  "cookies_count": 12,
  "session_file": "Secure/facebook_session/session_state.json",
  "message": "Human-readable status message"
}
```

**Errors**:

| Status | Meaning |
|--------|---------|
| `login_pending` | Browser opened, QR/login not yet completed |
| `error` | Playwright not installed, browser launch failed, navigation failed |

**Side effects**:
- Creates `Secure/facebook_session/` directory if missing
- Writes `Logs/actions.log` entry: `FACEBOOK | Login | STARTED`
- Writes `Logs/facebook_debug.log` for browser diagnostics

---

### Tool: `facebook_create_post`

**Purpose**: Publish a text post (with optional image) to the authenticated Facebook account.

**Input**:
```json
{
  "text": "string (required) — post content, max 63,206 characters",
  "image_path": "string (optional) — absolute or vault-relative path to image file"
}
```

**Output**:
```json
{
  "status": "success | fail | session_expired | validation_error",
  "post_url": "https://www.facebook.com/posts/...",
  "character_count": 420,
  "message": "Human-readable result"
}
```

**Validation gates** (checked before any browser action):
1. `text` is non-empty
2. `len(text) <= 63206`
3. If `image_path` provided: file exists on disk

**Errors**:

| Status | Meaning | Recovery |
|--------|---------|----------|
| `validation_error` | Text too long or image missing | Fix input, re-submit |
| `session_expired` | No valid Facebook session | Run `facebook_login` or setup script |
| `fail` | Post submission failed (network, Facebook error) | Watcher retries once after 60s |

**Side effects**:
- Logs: `FACEBOOK | facebook_create_post | SUCCESS | url:<post_url>`
- On fail: Logs `FACEBOOK | facebook_create_post | FAIL | error:<msg>`

---

### Tool: `facebook_check_status`

**Purpose**: Return the current session and server health status without triggering a login.

**Input**: _(no parameters)_

**Output**:
```json
{
  "server": "online",
  "session_exists": true,
  "session_valid": true,
  "session_file_size_bytes": 4200,
  "cookies_count": 12,
  "browser_active": true,
  "last_session_save": "2026-02-26T10:00:00",
  "dashboard_status": "active | login_pending | error"
}
```

**Errors**: None — always returns a status dict even if browser is not running.

**Side effects**: None (read-only status check).

---

## Instagram MCP Server (`instagram_mcp.py`)

### Tool: `instagram_login`

**Purpose**: Initialize Playwright browser, navigate to Instagram, and wait for manual login. Saves session after login.

**Input**: _(no parameters)_

**Output**:
```json
{
  "status": "logged_in | already_logged_in | login_pending | error",
  "session_saved": true,
  "cookies_count": 8,
  "session_file": "Secure/instagram_session/session_state.json",
  "message": "Human-readable status message"
}
```

**Errors**: Same taxonomy as `facebook_login`.

**Side effects**: Creates `Secure/instagram_session/`, writes debug log, appends action log.

---

### Tool: `instagram_create_post`

**Purpose**: Publish a photo post with caption to the authenticated Instagram account.

**Input**:
```json
{
  "image_path": "string (required) — absolute or vault-relative path to image file",
  "caption": "string (required) — post caption, max 2,200 characters"
}
```

**Output**:
```json
{
  "status": "success | fail | session_expired | validation_error",
  "post_url": "https://www.instagram.com/p/...",
  "character_count": 180,
  "hashtag_count": 7,
  "message": "Human-readable result"
}
```

**Validation gates** (checked before any browser action):
1. `image_path` is non-empty
2. `os.path.exists(image_path)` is True
3. `caption` is non-empty
4. `len(caption) <= 2200`

**Errors**:

| Status | Meaning | Recovery |
|--------|---------|----------|
| `validation_error` | Missing image, caption too long | Fix input, create error file in Needs_Action/errors/ |
| `session_expired` | No valid Instagram session | Run `instagram_login` or setup script |
| `fail` | Post submission failed | Watcher retries once after 60s |

**Special behaviour**: When `validation_error` due to missing image — the MCP tool writes an error file to `Needs_Action/errors/ERROR_instagram_<slug>.md` automatically.

**Side effects**:
- Logs: `INSTAGRAM | instagram_create_post | SUCCESS | url:<post_url>`
- On missing image: creates `Needs_Action/errors/` file + logs error

---

### Tool: `instagram_check_status`

**Purpose**: Return current session and server health status.

**Input**: _(no parameters)_

**Output**:
```json
{
  "server": "online",
  "session_exists": true,
  "session_valid": true,
  "session_file_size_bytes": 3800,
  "cookies_count": 8,
  "browser_active": true,
  "last_session_save": "2026-02-26T10:00:00",
  "dashboard_status": "active | login_pending | error"
}
```

**Errors**: None — always returns status dict.

---

## MCP Server Registration (`.mcp.json` additions)

```json
"facebook": {
  "command": "python",
  "args": [".claude/facebook_mcp.py"],
  "env": {
    "SESSION_PATH": "Secure/facebook_session/",
    "HEADLESS": "false",
    "PYTHONUNBUFFERED": "1",
    "AUTO_INIT_BROWSER": "true",
    "CONNECTION_MONITOR_INTERVAL": "30",
    "KEEPALIVE_INTERVAL": "10",
    "SESSION_SAVE_INTERVAL": "120",
    "RECONNECT_BASE_DELAY": "2",
    "RECONNECT_MAX_DELAY": "60",
    "RECONNECT_MAX_ATTEMPTS": "10"
  }
},
"instagram": {
  "command": "python",
  "args": [".claude/instagram_mcp.py"],
  "env": {
    "SESSION_PATH": "Secure/instagram_session/",
    "HEADLESS": "false",
    "PYTHONUNBUFFERED": "1",
    "AUTO_INIT_BROWSER": "true",
    "CONNECTION_MONITOR_INTERVAL": "30",
    "KEEPALIVE_INTERVAL": "10",
    "SESSION_SAVE_INTERVAL": "120",
    "RECONNECT_BASE_DELAY": "2",
    "RECONNECT_MAX_DELAY": "60",
    "RECONNECT_MAX_ATTEMPTS": "10"
  }
}
```

---

## Error Taxonomy

| Code | HTTP-equivalent | Meaning | Recovery |
|------|----------------|---------|----------|
| `validation_error` | 400 | Input failed pre-flight check | Fix and resubmit |
| `session_expired` | 401 | No valid login session | Re-run setup script |
| `not_approved` | 403 | Post lacks `[APPROVED]_` prefix | Security log, abort |
| `rate_limited` | 429 | Platform rate limit hit | Use `[RATE_LIMITED]_` prefix, wait |
| `fail` | 500 | Browser/network/platform error | Retry once, then escalate |
| `browser_launch_failed` | 503 | Playwright/Chromium unavailable | Run `playwright install chromium` |
