---
id: 060
title: Twitter Playwright MCP Migration
stage: green
date: 2026-03-05
surface: agent
model: claude-sonnet-4-6
feature: twitter-integration
branch: 005-twitter-integration
user: User
command: /sp.implement --feature "twitter-playwright-mcp"
labels: ["twitter", "playwright", "mcp", "migration", "no-api-keys", "session"]
links:
  spec: specs/005-twitter-integration/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - " - .claude/twitter_playwright_mcp.py (CREATED — ~700 lines, FastMCP+Playwright)"
  - " - .claude/setup_twitter.ps1 (CREATED — 5-step one-command login setup)"
  - " - .claude/skills/twitter_poster_playwright.md (CREATED — Mode 1 Draft + Mode 2 Publish)"
  - " - .claude/twitter_mcp.py (DELETED — Tweepy/API version removed)"
  - " - .claude/skills/twitter_poster.md (DELETED — API version removed)"
  - " - .claude/skills/twitter_summarizer.md (DELETED — API version removed)"
  - " - .mcp.json (FIXED — malformed JSON corrected, twitter entry points to twitter_playwright_mcp.py)"
  - " - .env (UPDATED — API key stubs replaced with Playwright session config)"
  - " - .claude/orchestrator.py (UPDATED — skill reference updated to twitter_poster_playwright)"
  - " - .claude/twitter_watcher.py (UPDATED — log notes reference twitter_poster_playwright)"
  - " - Dashboard.md (UPDATED — Phase 3 table, MCP Health, Service Status, Recent Activity)"
tests:
  - " - (none automated — T043 smoke test pending: run setup_twitter.ps1 + twitter_check_status)"
---

## Prompt

/sp.implement --feature "twitter-playwright-mcp"

## PROBLEM:
Current Twitter implementation uses Tweepy (API keys) which doesn't match project's Playwright pattern. Need to replace with Playwright-based automation and clean up unnecessary files.

## FIX:

### 1. DELETE UNNECESSARY FILES (CLEANUP)
Remove these files as they are no longer needed:
- `.claude/twitter_mcp.py` (Tweepy/API version)
- `.claude/skills/twitter_poster.md` (API version)
- `.claude/skills/twitter_summarizer.md` (API version)
- `.claude/twitter_watcher.py` (if it was built for API version)
- Any other Twitter-related files not following Playwright pattern

### 2. CREATE NEW PLAYWRIGHT-BASED IMPLEMENTATION

#### 2.1 Twitter Playwright MCP Server
Create `.claude/twitter_playwright_mcp.py` using FastMCP + Playwright with same pattern as whatsapp_fastmcp.py, facebook_mcp.py, instagram_mcp.py

#### 2.2 Setup Script
Create `.claude/setup_twitter.ps1` for one-command login

#### 2.4 Twitter Poster Skill
Create `.claude/skills/twitter_poster_playwright.md`

#### 2.5 Update Configuration
- Update `.mcp.json` to use `twitter_playwright_mcp.py`
- Update `.env` (remove API keys, add any needed settings)
- Update `Dashboard.md` with Twitter status

## Response snapshot

Completed the full Twitter/X Playwright migration:

1. **Deleted** 3 old API files: `twitter_mcp.py`, `twitter_poster.md`, `twitter_summarizer.md`
2. **Created** `twitter_playwright_mcp.py` (~700 lines) — FastMCP + Playwright matching instagram_mcp.py pattern exactly. Tools: `twitter_login`, `twitter_check_status`, `twitter_post`, `twitter_timeline`, `twitter_search`, `twitter_get_mentions`. Session in `Secure/twitter_session/`. Twitter/X selectors: `[data-testid="SideNav_NewTweet_Button"]`, `[data-testid="tweetTextarea_0"]`, `[data-testid="tweetButtonInline"]`.
3. **Created** `setup_twitter.ps1` — 5-step setup: check Python, install deps (mcp[cli]+playwright+chromium), check existing session cookies, create directories, launch MCP server with `AUTO_INIT_BROWSER=true`.
4. **Created** `twitter_poster_playwright.md` skill — Mode 1 Draft + Mode 2 Publish, uses `twitter_post` MCP tool, 280 char hard limit.
5. **Fixed** `.mcp.json` — malformed JSON corrected (twitter entry was outside `mcpServers` object), now properly nested and pointing to `twitter_playwright_mcp.py`.
6. **Updated** `.env` — replaced `TWITTER_API_KEY/SECRET/ACCESS_TOKEN/SECRET` stubs with Playwright session config (`TWITTER_SESSION_PATH`, `TWITTER_HEADLESS`).
7. **Updated** `orchestrator.py` — skill reference in `_spawn_claude()` changed from `twitter_poster` to `twitter_poster_playwright`.
8. **Updated** `twitter_watcher.py` — log notes updated to `twitter_poster_playwright_mode1/2`.
9. **Updated** `Dashboard.md` — Phase 3 table, MCP Health, Service Status, Recent Activity, and header all reflect Playwright migration.

## Outcome

- ✅ Impact: Twitter/X implementation now matches WhatsApp/Facebook/Instagram Playwright pattern — no API keys required, login once, session persists
- 🧪 Tests: T043 smoke test pending (manual: run setup_twitter.ps1, verify twitter_check_status)
- 📁 Files: 3 deleted, 3 created, 5 updated
- 🔁 Next prompts: Run `powershell -File .claude/setup_twitter.ps1` to login; then `twitter_check_status`; then T043 smoke test; then Phase 4 (Weekly Audit)
- 🧠 Reflection: .mcp.json had pre-existing malformed JSON (twitter entry outside mcpServers closing brace) — fixed as part of migration. twitter_watcher.py was already platform-agnostic (no Tweepy imports) so kept and only updated log note strings.

## Evaluation notes (flywheel)

- Failure modes observed: .mcp.json structural bug (mismatched braces) from original implementation — would have caused MCP server load failure
- Graders run and results (PASS/FAIL): JSON validity — PASS (rewritten with correct structure)
- Prompt variant (if applicable): null
- Next experiment: Run T043 smoke test end-to-end: setup_twitter.ps1 → login → twitter_check_status → drop test Needs_Action/twitter_test.md → verify orchestrator detects, Claude drafts, file appears in Plans/
