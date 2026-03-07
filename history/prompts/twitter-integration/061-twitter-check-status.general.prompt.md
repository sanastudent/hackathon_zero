---
id: 061
title: Twitter Check Status
stage: general
date: 2026-03-06
surface: agent
model: claude-sonnet-4-6
feature: twitter-integration
branch: 005-twitter-integration
user: User
command: twitter_check_status
labels: ["twitter","status","health-check"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - none
tests:
  - none
---

## Prompt

Use twitter_check_status

## Response snapshot

Called mcp__twitter__twitter_check_status. Result:
- server: online
- session_valid: true
- cookies_count: 18
- browser_active: true
- dashboard_status: active
- last_session_save: 2026-03-06T00:29:55.715131

## Outcome

- Impact: Confirmed Twitter/X MCP server is online and session is active and valid.
- Tests: none
- Files: none
- Next prompts: Post a tweet, search Twitter, or get mentions.
- Reflection: Quick health check confirmed Twitter integration is fully operational.

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results (PASS/FAIL): n/a
- Prompt variant (if applicable): n/a
- Next experiment: n/a
