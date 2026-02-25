# Quickstart: Silver Tier Setup

**Feature**: 002-silver-tier
**Date**: 2026-02-14
**Prerequisite**: Bronze Tier complete and stable

---

## Step 1: Create Required Folders

```powershell
# From project root
mkdir Pending_Approval
New-Item -Path "Pending_Approval/.gitkeep" -ItemType File -Force
mkdir -Force Needs_Action/errors
New-Item -Path "Needs_Action/errors/.gitkeep" -ItemType File -Force
```

## Step 2: Set Up Gmail MCP Server

### 2a. Create Google Cloud OAuth Credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project (or select existing)
3. Enable the **Gmail API** under APIs & Services
4. Go to **Credentials** → Create Credentials → **OAuth 2.0 Client ID**
5. Application type: **Desktop app**
6. Download the credentials JSON

### 2b. Get Refresh Token

Run the OAuth flow to obtain a refresh token (one-time):
```bash
# Using the MCP server's built-in auth flow
npx -y @anthropic/gmail-mcp-server auth
# Follow the browser-based OAuth consent flow
# Copy the refresh token when displayed
```

### 2c. Add Gmail Credentials to .env

Create `.env` in project root (if it doesn't exist):
```env
# Gmail MCP Server Credentials
GMAIL_CLIENT_ID=your-client-id.apps.googleusercontent.com
GMAIL_CLIENT_SECRET=your-client-secret
GMAIL_REFRESH_TOKEN=your-refresh-token
```

### 2d. Configure MCP Server

Add Gmail to `.claude/mcp_config.json`:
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

## Step 3: Set Up LinkedIn MCP Server

### 3a. Create LinkedIn Developer App

1. Go to [LinkedIn Developer Portal](https://developer.linkedin.com/)
2. Create a new app
3. Add the **"Share on LinkedIn"** product (self-serve, no approval needed)
4. Note the Client ID and Client Secret
5. Set redirect URI to `http://localhost:3000/callback`

### 3b. Get Access Token

Run the OAuth 2.0 3-legged flow:
```bash
# Using the custom LinkedIn MCP server auth
python -m linkedin_mcp_server auth
# Follow the browser-based OAuth consent flow
# Copy the access token (valid for 60 days)
```

### 3c. Add LinkedIn Credentials to .env

Append to `.env`:
```env
# LinkedIn MCP Server Credentials
LINKEDIN_CLIENT_ID=your-linkedin-client-id
LINKEDIN_CLIENT_SECRET=your-linkedin-client-secret
LINKEDIN_ACCESS_TOKEN=your-linkedin-access-token
```

### 3d. Add LinkedIn to MCP Config

Update `.claude/mcp_config.json`:
```json
{
  "mcpServers": {
    "gmail": { "..." : "..." },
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

## Step 4: Configure Gmail Filters

Create `.claude/gmail_filters.txt`:
```text
# Gmail Filter List - emails matching these will be skipped
# One entry per line. Lines starting with # are comments.
# Exact match: sender@example.com
# Domain wildcard: *@domain.com

# Example filters (uncomment to use):
# *@newsletter.example.com
# noreply@github.com
```

## Step 5: Configure Schedule

Create `.claude/schedule_config.txt`:
```text
daily_briefing_time=08:00
weekly_summary_time=09:00
weekly_summary_day=Monday
timezone=US/Eastern
gmail_poll_interval_minutes=5
```

## Step 6: Set Up Scheduled Tasks (Windows)

Use the provided setup script (run as Administrator):
```powershell
# Preview what will be created (dry run)
powershell -ExecutionPolicy Bypass -File .claude/setup_schedules.ps1 -DryRun

# Create the scheduled tasks
powershell -ExecutionPolicy Bypass -File .claude/setup_schedules.ps1

# Verify tasks were created
powershell -ExecutionPolicy Bypass -File .claude/setup_schedules.ps1 -List

# To remove tasks later
powershell -ExecutionPolicy Bypass -File .claude/setup_schedules.ps1 -Remove
```

The script reads times from `.claude/schedule_config.txt` (default: daily at 8:00 AM, weekly Monday at 9:00 AM).

## Step 7: Verify Setup

Run these checks to confirm Silver Tier readiness:

- [ ] `Pending_Approval/` folder exists
- [ ] `Needs_Action/errors/` folder exists
- [ ] `.env` file has Gmail credentials (CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN)
- [ ] `.env` file has LinkedIn credentials (CLIENT_ID, CLIENT_SECRET, ACCESS_TOKEN)
- [ ] `.claude/mcp_config.json` has gmail and linkedin servers configured
- [ ] `.claude/gmail_filters.txt` exists (can be empty)
- [ ] `.claude/schedule_config.txt` exists with defaults
- [ ] Gmail MCP server responds: test with `gmail_list_unread`
- [ ] LinkedIn MCP server responds: test with `linkedin_get_profile`
- [ ] Windows Task Scheduler has both tasks registered
- [ ] `.env` is listed in `.gitignore`

## Step 8: First Run Checklist

1. **Test approval workflow**: Create a test draft in `Plans/`, submit for approval, approve, verify it routes correctly
2. **Test Gmail send**: Create an email draft, approve it, verify the email arrives
3. **Test Gmail watcher**: Send a test email to yourself, wait 5 minutes, check `Needs_Action/` for the task file
4. **Test LinkedIn post**: Create a LinkedIn content request, draft it, approve, verify it posts
5. **Test daily briefing**: Manually trigger: `claude "Generate the daily morning briefing"`
6. **Test Dashboard**: Verify approval queue, service status, and external actions sections appear

---

## Troubleshooting

| Issue | Cause | Fix |
|-------|-------|-----|
| Gmail MCP won't start | Missing credentials | Check `.env` has all 3 Gmail env vars |
| LinkedIn post fails | Token expired | Re-run OAuth flow, update `.env` |
| Gmail watcher misses emails | Filter too aggressive | Check `.claude/gmail_filters.txt` |
| Scheduled task doesn't run | Claude not in PATH | Add Claude CLI to system PATH |
| Approval item stuck | No timeout check | Run dashboard update to trigger timeout alerts |

---

**Document Version**: 1.0
**Last Updated**: 2026-02-14
