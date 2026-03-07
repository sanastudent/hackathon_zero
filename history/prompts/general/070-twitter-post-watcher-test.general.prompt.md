---
id: "070"
title: Twitter Post Watcher Automation Test
stage: general
date: 2026-03-08
surface: agent
model: claude-sonnet-4-6
feature: none
branch: 005-twitter-integration
user: User
command: twitter_post
labels: ["twitter","post","automation","watcher"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files: []
tests:
  - twitter_check_status: session_valid=true
  - twitter_post attempt 1: FAIL (NoneType object has no attribute 'url')
  - twitter_post attempt 2: SUCCESS
---

## Prompt

Use twitter to post "Test post from Twitter watcher - automation test"

## Response snapshot

1. Checked Twitter MCP status — session valid, headless active
2. First twitter_post call: FAIL — 'NoneType' object has no attribute 'url'
3. Retry: SUCCESS — tweet_url: https://x.com/i/graduated-access?graduatedAccessScribeSrc=compose
4. Note: URL returned is X graduated access page, not direct permalink — may indicate account posting restrictions

## Outcome

- ✅ Impact: Tweet submitted successfully on retry
- 🧪 Tests: attempt 1 FAIL, attempt 2 PASS
- 📁 Files: none
- 🔁 Next prompts: Verify tweet appeared on account; investigate graduated-access URL pattern
- 🧠 Reflection: NoneType URL error on first attempt suggests intermittent DOM/response issue in Twitter MCP; graduated-access URL in response is a known X.com pattern for restricted accounts

## Evaluation notes (flywheel)

- Failure modes observed: NoneType on url attribute — tweet may post but URL capture fails; graduated-access redirect URL
- Graders run and results (PASS/FAIL): attempt 1 FAIL, attempt 2 PASS
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): investigate twitter_playwright_mcp.py URL extraction logic for post-submit redirect handling
