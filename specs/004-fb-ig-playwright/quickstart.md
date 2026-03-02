# Quickstart: Facebook & Instagram Integration (Gold Tier Phase 2)

**Pre-requisites**: Silver Tier complete, Python 3.10+, `mcp[cli]` and `playwright` installed.

---

## One-Time Setup (Per Platform)

### Facebook Setup

```powershell
# Step 1: Run setup script (opens browser for first-time login)
powershell -File .claude/setup_facebook.ps1

# What happens:
# [1/5] Checks Python
# [2/5] Checks/installs dependencies (mcp[cli], playwright, chromium)
# [3/5] Checks existing session — shows cookie count if found
# [4/5] Creates Secure/facebook_session/ and Logs/ directories
# [5/5] Starts MCP server with browser visible (first run) or headless (session found)

# On first run: A Chrome window opens to https://www.facebook.com
# → Log in to your Facebook account manually
# → Session saves automatically after login detection
# → Window can be closed; server stays running headless from now on
```

### Instagram Setup

```powershell
# Same pattern as Facebook
powershell -File .claude/setup_instagram.ps1

# On first run: A Chrome window opens to https://www.instagram.com
# → Log in manually
# → Session saves automatically
```

---

## Daily Usage

### Create a Facebook Post Draft

1. Drop a content request file in `Needs_Action/`:

```markdown
<!-- Needs_Action/facebook_product_launch.md -->
Topic: New product launch announcement
Key points:
- Product name: AutoReply Pro
- Benefit: Saves 2 hours/day on email
- Special offer: 20% off this week
Audience: Small business owners
```

2. Watcher detects the file → creates draft in `Plans/facebook_product_launch.md` within 60 seconds

3. Review the draft → submit for approval using `approval_processor`

4. Approve the post → `Pending_Approval/[APPROVED]_facebook_product_launch.md`

5. Watcher publishes within 60 seconds → `Done/[POSTED]_facebook_product_launch.md`

---

### Create an Instagram Post

Instagram requires an image. Drop:

```markdown
<!-- Needs_Action/instagram_product_launch.md -->
Topic: Product launch visual post
Key points:
- AutoReply Pro launch
- Save 2 hours daily
- Limited offer
Image Path: C:\Users\User\Desktop\hackathon_zero\Assets\product_launch.jpg
Audience: Entrepreneurs and solopreneurs
```

> Note: `Image Path` is required. Missing it creates an error file in `Needs_Action/errors/`.

---

### Cross-Platform Content Planning

Use the `social_content_planner` skill for one topic → three drafts:

```
Topic: AI automation in 2026
```

Creates within 90 seconds:
- `Plans/linkedin_ai_automation_2026.md` (≤3,000 chars, 3–5 hashtags, professional)
- `Plans/facebook_ai_automation_2026.md` (casual, 2–3 hashtags, conversational)
- `Plans/instagram_ai_automation_2026.md` (≤2,200 chars, 5–10 hashtags, emojis, requires image assignment)

---

## Session Management

### Check Session Status

```
# Via MCP tool (in Claude Code)
Use: facebook_check_status
Use: instagram_check_status
```

**Session valid**: `session_valid: true`, `cookies_count > 0`
**Login pending**: `session_valid: false` → run setup script

### Session Expires?

Sessions typically last 30–90 days. If expired:

```powershell
# Re-run setup script — browser opens for re-login
powershell -File .claude/setup_facebook.ps1
# OR
powershell -File .claude/setup_instagram.ps1
```

Dashboard shows `login_pending` in Social Media Status section when session expires.

---

## Troubleshooting

### Browser won't launch (exitCode=21)

```powershell
# Fix 1: Reinstall Chromium
playwright install chromium

# Fix 2: Clear stale lock files
Remove-Item -Force "Secure\facebook_session\lockfile" -ErrorAction SilentlyContinue
Remove-Item -Force "Secure\facebook_session\SingletonLock" -ErrorAction SilentlyContinue
# Same for instagram_session/

# Fix 3: Close other Chrome windows and retry
```

### Post not published after approval

1. Check `Logs/actions.log` for error entries with `FAIL`
2. If `session_expired` → re-run setup script
3. If `validation_error` → check character count and image path in the draft
4. If `[RETRY_FAILED]_` prefix → manual action required; check `Logs/actions.log` for error

### Instagram "image not found" error

- Verify `Image Path` in the request file exists on disk
- Use absolute paths (e.g., `C:\Users\User\Desktop\hackathon_zero\Assets\image.jpg`)
- Supported formats: jpg, jpeg, png, heic

---

## File Prefixes Reference

| Prefix | Location | Meaning |
|--------|----------|---------|
| _(none)_ | `Needs_Action/` | New content request |
| `[AWAITING]_` | `Pending_Approval/` | Submitted, awaiting human review |
| `[APPROVED]_` | `Pending_Approval/` | Approved, ready to publish |
| `[POSTED]_` | `Done/` | Successfully published |
| `[RETRY_FAILED]_` | `Pending_Approval/` | Failed after retry — needs human |
| `[RATE_LIMITED]_` | `Pending_Approval/` | Rate limited — retry later |
| `ERROR_` | `Needs_Action/errors/` | Processing error, needs review |
