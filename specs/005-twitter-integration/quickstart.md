# Quickstart: Twitter/X Integration (005-twitter-integration)

**Date**: 2026-03-04
**Branch**: 005-twitter-integration

---

## Prerequisites

1. A Twitter/X developer account with a project and app created at [developer.twitter.com](https://developer.twitter.com)
2. App access level: **Basic** (recommended) or Free (posting only; reads/search will be restricted)
3. Python 3.11+ installed
4. The `mcp[cli]` package already installed (from prior tiers)

---

## Step 1: Get Twitter API Credentials

1. Go to [developer.twitter.com](https://developer.twitter.com) → **Projects & Apps** → select your app
2. Navigate to **Keys and Tokens**
3. Copy the following values:
   - **API Key** (Consumer Key)
   - **API Key Secret** (Consumer Secret)
   - **Access Token** (User-level — your account)
   - **Access Token Secret** (User-level — your account)
4. Ensure the app has **Read and Write** permissions (Settings → App permissions → set to "Read and Write")

---

## Step 2: Add Credentials to `.env`

Open `.env` at the project root and add:

```env
TWITTER_API_KEY=your_api_key_here
TWITTER_API_SECRET=your_api_secret_here
TWITTER_ACCESS_TOKEN=your_access_token_here
TWITTER_ACCESS_SECRET=your_access_secret_here
```

> **Security**: Never commit `.env` to git. It is already in `.gitignore`.

---

## Step 3: Install Tweepy

```bash
pip install tweepy
```

Or if using the project virtual environment:

```bash
.venv/Scripts/pip install tweepy   # Windows
# or
.venv/bin/pip install tweepy        # Unix/Mac
```

---

## Step 4: Add the Twitter MCP Server to `.mcp.json`

Add the following entry to the `mcpServers` object in `.mcp.json`:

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

**Optional — enable mention polling** (requires Basic tier):

```json
"TWITTER_MENTION_POLLING": "true",
"TWITTER_MENTION_INTERVAL": "900"
```

---

## Step 5: Verify the Connection

In Claude Code, run:

```
Use the twitter_check_status tool to verify the Twitter connection.
```

Expected response:
```json
{
  "status": "ok",
  "credentials_configured": true,
  "handle": "@yourhandle",
  "user_id": "1234567890"
}
```

If you see `credentials_error`, double-check that `.env` credentials match the Twitter Developer Portal exactly.

---

## Step 6: Start the Watcher

Run the Twitter watcher in a terminal (keeps running in background):

```bash
python .claude/twitter_watcher.py
```

The watcher polls every 30 seconds by default. To change the interval:

```env
TWITTER_WATCH_INTERVAL=60
```

---

## Step 7: Post Your First Tweet

1. Create a content request file:
   ```
   Needs_Action/twitter_test_post.md
   ```
   Contents:
   ```markdown
   Topic: Testing my new Twitter AI automation
   Key Points:
   - Automated draft creation
   - Human approval required before posting
   - Powered by Claude Code
   Tone: casual
   ```

2. The watcher detects the file and logs `DRAFT | twitter_test_post.md | DETECTED`
3. In Claude, the `twitter_poster` skill (Mode 1) creates `Plans/twitter_test_post.md`
4. Review the draft in `Plans/`
5. Copy to `Pending_Approval/[APPROVED]_twitter_test_post.md`
6. The watcher detects the approved file and calls the `twitter_post` MCP tool
7. Tweet is published; file moves to `Done/[POSTED]_twitter_test_post.md`
8. Check `Logs/actions.log` for the `TWEET | ... | SUCCESS | url:...` entry

---

## Troubleshooting

| Symptom | Likely Cause | Fix |
|---------|-------------|-----|
| `credentials_error` in health check | Wrong API keys | Re-copy from Twitter Developer Portal |
| `AUTH_FORBIDDEN` on posting | App permissions set to "Read only" | Change app to "Read and Write" in Developer Portal |
| `RATE_LIMITED` | Posting too frequently | Free tier: 50 tweets/month cap. Wait or upgrade to Basic |
| `TIER_RESTRICTED` on search/mentions | Free tier account | Upgrade to Basic tier, or set `TWITTER_MENTION_POLLING=false` |
| Tweet text exceeds 280 chars | Draft character count error | Edit the draft to shorten the text |
| Image not attaching | Image file path wrong or file missing | Verify the path exists on disk before approval |

---

## File Paths Summary

| File | Purpose |
|------|---------|
| `.claude/twitter_mcp.py` | FastMCP server (Twitter API) |
| `.claude/twitter_watcher.py` | File system watcher |
| `.claude/skills/twitter_poster.md` | Draft + Publish skill |
| `.claude/skills/twitter_summarizer.md` | Long-content summarizer skill |
| `.claude/.twitter_watcher_state.json` | Watcher deduplication state |
| `Needs_Action/twitter_*.md` | Content requests |
| `Plans/twitter_*.md` | Tweet drafts |
| `Pending_Approval/[APPROVED]_twitter_*.md` | Approved tweets awaiting publish |
| `Done/[POSTED]_twitter_*.md` | Published tweet records |
| `Logs/actions.log` | Audit trail |
