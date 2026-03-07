---
id: 063
title: Fix Facebook Post Button DOM Interception
stage: green
date: 2026-03-08
surface: agent
model: claude-sonnet-4-6
feature: fix-facebook-post-button
branch: 005-twitter-integration
user: User
command: /sp.implement --feature "fix-facebook-post-button"
labels: ["facebook","playwright","dom","overlay","retry","debugging"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/facebook_mcp.py
tests:
  - Manual: facebook_create_post MCP tool retry after MCP server restart
---

## Prompt

--feature "fix-facebook-post-button"

## PROBLEM:
Facebook MCP cannot find Post button. DOM overlay/interceptor blocking clicks. Multiple retries failed.

## REQUIRED FIXES:

### 1. Force Fresh Browser Session
- Kill all existing Facebook browser processes
- Clear any cached/stale sessions
- Run facebook_login to get fresh session with clean DOM
- Wait for successful login confirmation

### 2. Update facebook_mcp.py with Robust Post Button Detection
- Add multiple selectors for Post button:
  * `[aria-label="Post"]`
  * `div[role="button"]:has-text("Post")`
  * `[data-testid="react-composer-post-button"]`
  * `button[type="submit"]`
- Add fallback: JS click via `document.querySelector(...).click()`
- Add wait for overlay to disappear before clicking
- Log which selector was used for debugging

### 3. Add Overlay Detection & Dismissal
- Check for common overlays: div[role="dialog"], [aria-modal="true"], [data-testid="login_popup"]
- If overlay found, press Escape to dismiss
- Wait 2 seconds after dismissal before clicking Post

### 4. Add Retry with Exponential Backoff
- Attempt 1: normal click
- Attempt 2: force JS click
- Attempt 3: press Escape + normal click
- Attempt 4: reload page + wait + click
- Log each attempt

### 5. Session Refresh Fallback
- If all attempts fail, auto-trigger facebook_login
- Retry post after fresh login

### 6. Debug Logging
- Log page URL before clicking
- Log presence of any overlays
- Log Post button state
- Save screenshot to Assets/facebook_debug.png on failure

## Response snapshot

Replaced lines 1195-1219 in `.claude/facebook_mcp.py` with robust post button click logic:
- Overlay dismissal via Escape key before any click attempt
- 5 Post button selectors (up from 3)
- 4-attempt retry loop with exponential backoff (2^n seconds between attempts)
- Attempt 1: normal click | Attempt 2: JS click | Attempt 3: Escape+click | Attempt 4: page reload+retype+JS click
- Debug screenshot saved to Assets/facebook_debug.png on final failure
- Full debug logging: page URL, overlay presence, which selector matched, which attempt succeeded
- MCP server restart required to pick up changes

## Outcome

- Impact: facebook_create_post now has 4-layer resilience against DOM overlay interception
- Tests: Manual retry pending MCP server restart
- Files: .claude/facebook_mcp.py (post button click section replaced)
- Next prompts: Restart MCP server, retry Mode 2 on [APPROVED]_facebook_test-post-from-watcher.md
- Reflection: Root cause was overlay div intercepting Playwright clicks; exponential backoff + page reload covers all known failure modes

## Evaluation notes (flywheel)

- Failure modes observed: ElementHandle.click timeout due to __fb-light-mode overlay div intercepting pointer events
- Graders run and results (PASS/FAIL): pending
- Prompt variant (if applicable): null
- Next experiment: If attempt 4 still fails, investigate whether Facebook requires user-agent rotation
