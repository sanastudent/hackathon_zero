# Gmail Watcher Diagnosis Report

**Date**: 2026-02-24
**Analyst**: Claude Code (Silver Tier AI Employee)
**Feature**: diagnose-gmail-watcher-issue

---

## 1. Summary of Findings

| Item | Finding |
|---|---|
| Error | `invalid_scope: Bad Request` |
| Root Cause | OAuth2 scope mismatch between refresh token and requested scopes |
| Secondary Issue | Error handler does not catch `invalid_scope` (only catches `invalid_grant`) |
| Impact | Gmail watcher cannot poll inbox; emails not detected |
| Fix Type | Code change (scope alignment) OR re-generate refresh token |

---

## 2. Error Evidence from Logs

### `Logs/actions.log` (2026-02-24 14:10 session):
```
14:10:26,861 [GmailWatcher] ERROR Unexpected error fetching Gmail messages:
  ('invalid_scope: Bad Request', {'error': 'invalid_scope', 'error_description': 'Bad Request'})
14:15:29,544 [GmailWatcher] ERROR Unexpected error fetching Gmail messages:
  ('invalid_scope: Bad Request', {'error': 'invalid_scope', 'error_description': 'Bad Request'})
```

### `Logs/gmail_refresh.log` (earlier session 01:40):
```
01:40:23 | REFRESH | SUCCESS | reason:401_or_invalid_grant | last_refresh:first-refresh
01:45:24 | REFRESH | FAIL    | reason:401_or_invalid_grant | last_refresh:5.0m ago
01:50:25 | REFRESH | FAIL    | reason:401_or_invalid_grant | last_refresh:10.0m ago
```

**Pattern**: Two distinct error phases:
1. Early session: `invalid_grant` (token expired/revoked) — token refresh attempted
2. Later session: `invalid_scope` — **different root cause, scope mismatch**

---

## 3. Scope Analysis

### Current Scopes Requested in Code

**`.claude/gmail_watcher.py`** (`_get_credentials()`, line 168):
```python
scopes=[
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.readonly",
]
```

**`.claude/gmail_fastmcp.py`** (`_get_credentials()`, line 191):
```python
scopes=[
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
]
```

### What Scope is Actually Needed

The `invalid_scope` error means Google rejected the scope strings because:
1. The refresh token was originally authorized with a **different scope** (most likely `https://mail.google.com/` — the legacy full Gmail access scope used by most desktop OAuth flows), OR
2. One or more requested scopes are **not enabled** in the Google Cloud Console OAuth consent screen

**Recommended scope**: `https://mail.google.com/` — this single scope grants full Gmail access (read, send, modify, labels) and is what most Gmail OAuth flows generate by default.

---

## 4. Configuration Mismatches Found

### Mismatch 1: Scope String Format
- **Refresh token likely authorized with**: `https://mail.google.com/`
- **Code requesting**: `gmail.modify` + `gmail.readonly` (+ `gmail.send` in fastmcp)
- **Effect**: Google rejects the token refresh with `invalid_scope`

### Mismatch 2: Error Handler Gap in `gmail_watcher.py`
At line 424-456 (`_fetch_new_messages`), the error handler checks for:
```python
is_auth_error = (
    status_code == 401
    or "invalid_grant" in detail.lower()
    or "token has been expired" in detail.lower()
    or "token has been revoked" in detail.lower()
)
```
`invalid_scope` is NOT in this list → falls through to "Unexpected error" → **no retry, no alert, silent failure**.

### Mismatch 3: Scopes Differ Between the Two Files
- `gmail_watcher.py`: 2 scopes
- `gmail_fastmcp.py`: 3 scopes (adds `gmail.send`)
- These should be identical; inconsistency could cause token conflicts

### Mismatch 4: Token Refresh Does Not Fix `invalid_scope`
The `_try_refresh()` method calls `_connect()` → `_get_credentials()` → same wrong scopes.
Refreshing the service with the same wrong scopes will always produce `invalid_scope` again.

---

## 5. Fix Steps

### Fix A: Change Scopes to `https://mail.google.com/` (Recommended — no re-auth needed)

Update **both** files to use the single full-access Gmail scope:

**`.claude/gmail_watcher.py`** (line 168):
```python
# BEFORE:
scopes=[
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.readonly",
]
# AFTER:
scopes=["https://mail.google.com/"]
```

**`.claude/gmail_fastmcp.py`** (line 191):
```python
# BEFORE:
scopes=[
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
]
# AFTER:
scopes=["https://mail.google.com/"]
```

**Why this works**: Most Gmail OAuth refresh tokens are issued with `https://mail.google.com/` as the scope when using `google-auth-oauthlib` flows. This scope string must match exactly.

### Fix B: Add `invalid_scope` to the Error Handler

**`.claude/gmail_watcher.py`** (line 424):
```python
is_auth_error = (
    status_code == 401
    or "invalid_grant" in detail.lower()
    or "invalid_scope" in detail.lower()       # ADD THIS
    or "token has been expired" in detail.lower()
    or "token has been revoked" in detail.lower()
)
```

### Fix C: Re-generate the Refresh Token (If Fix A doesn't resolve it)

If the Google Cloud Console OAuth consent screen was configured with only specific scopes
(not `https://mail.google.com/`), run the OAuth flow again:

1. Go to Google Cloud Console → APIs & Services → OAuth consent screen
2. Ensure **Gmail API** is enabled under "Scopes"
3. Add scope: `https://mail.google.com/`
4. Re-run the OAuth authorization flow to get a new refresh token
5. Update `GMAIL_REFRESH_TOKEN` in `.env`

### Fix D: Verify Google Cloud Console Configuration

- Go to: https://console.cloud.google.com/apis/credentials
- Confirm the OAuth 2.0 Client ID matches `GMAIL_CLIENT_ID` in `.env`
- Confirm Gmail API is enabled: APIs & Services → Enabled APIs
- Confirm OAuth consent screen test users list includes your Gmail address

---

## 6. Priority Order

1. **Apply Fix A** (change scope strings to `https://mail.google.com/`) — 2-line change, no re-auth
2. **Apply Fix B** (add `invalid_scope` to handler) — prevents silent failure in future
3. **Run `test_gmail_minimal.py`** to confirm the fix works
4. **If still failing**, apply Fix C (re-generate token)

---

## 7. Test Script

Run `.claude/test_gmail_minimal.py` after applying Fix A:
```bash
python .claude/test_gmail_minimal.py
```

Expected output on success:
```
[OK] Credentials built
[OK] Service built
[OK] Token refresh complete
[OK] API call succeeded — N unread messages found
```
