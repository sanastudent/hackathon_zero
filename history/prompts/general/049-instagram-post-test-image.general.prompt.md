---
id: 049
title: Instagram Post Test Image
stage: general
date: 2026-03-03
surface: agent
model: claude-sonnet-4-6
feature: gold-tier-social
branch: gold-tier-phase2-social
user: User
command: Use instagram to post a test image with caption "Test post from AI Employee"
labels: ["instagram","social","automation","bug-fix","playwright"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/instagram_mcp.py
tests:
  - mcp__instagram__instagram_check_status
  - mcp__instagram__instagram_create_post
---

## Prompt

Use instagram to post a test image with caption "Test post from AI Employee"

## Response snapshot (Session 1 — file input fix)

1. Checked Instagram session status — valid, 11 cookies, browser active.
2. Called `instagram_create_post` with `Assets/instagram_smoke_test.png` and caption `"Test post from AI Employee"`.
3. Post failed: `"Could not find file upload input. Instagram DOM may have changed."`
4. Root cause identified: `wait_for_selector('input[type=file]')` waits for a VISIBLE element; Instagram's file input is always hidden (`display:none`).
5. Fixed `.claude/instagram_mcp.py` — changed to `state='attached'` + added 3 fallback strategies (button clicks, JS-based search).
6. Fix requires MCP server restart to take effect (process loaded old code at startup).

## Response snapshot (Session 2 — caption input + session fix)

1. Session shows 7 cookies — file upload now succeeds but post still fails with `"Could not find caption input"`.
2. Log analysis revealed two root causes:
   - **Root cause A**: After file upload, Instagram navigates to `/create/style/` which redirects to `/accounts/login/` — the session is valid for viewing but NOT for post creation (write-scope cookies expired).
   - **Root cause B**: The "Next" button selector `button:has-text("Next")` was not matching — either never found or the modal isn't rendering properly in headless-adjacent mode.
3. Fixed `instagram_mcp.py`:
   - Added login-redirect check after file upload (`session_expired` return instead of hanging timeouts)
   - Added early-exit if caption screen is already detected before clicking Next
   - Extended Next clicks from 3 to 4 attempts, increased sleep to 2s, added `[aria-label="Next"]` selector
   - Extended caption selectors: added `div[aria-label*="Write a caption"]`, `div[contenteditable="true"]`
   - Increased post-upload wait from 3s to 5s
4. Killed stale Instagram MCP processes (4 instances); new processes spawned but MCP tools disconnected from this conversation.

## Outcome

- ✅ Code fixes applied in `.claude/instagram_mcp.py`
- ❌ Post not yet successful — requires Claude Code restart to reconnect MCP tools
- 🔑 Likely real fix: `instagram_login` must be called after restart to get fresh write-scope cookies
- 🔁 Next steps: **Restart Claude Code → run `instagram_login` → retry `instagram_create_post`**
- 🧠 Reflection: Instagram uses different session scopes for read vs write — 7 cookies may not include the write-scope token needed for `/create/style/` navigation

## Evaluation notes (flywheel)

- Failure modes observed: Session insufficient for write operations; "Next" button not found
- Graders run and results (PASS/FAIL): instagram_create_post → FAIL (both sessions)
- Root cause: session_expired mid-flow + caption selector mismatch
- Next experiment: After restart, call `instagram_login` first then `instagram_create_post` immediately
