---
id: "051"
title: Instagram Video Capture Test Post
stage: general
date: 2026-03-04
surface: agent
model: claude-sonnet-4-6
feature: none
branch: gold-tier-phase2-social
user: User
command: instagram post test image
labels: ["instagram", "mcp", "post", "lockfile-fix"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/kill_ig_lock.ps1
tests:
  - instagram_create_post success response
---

## Prompt

Use instagram to post a test image with caption "Video capture test - Instagram working"

## Response snapshot

1. Checked Instagram MCP status — session valid (11 cookies, browser_active: true).
2. Called `instagram_create_post` with `Assets/instagram_smoke_test.png` — failed with exitCode=21 (browser launch conflict).
3. Diagnosed: Chrome pid 7532 ("Instagram - Google Chrome") + 8 child processes holding stale lockfile on `Secure/instagram_session/`.
4. User approved killing the process. Wrote and ran `.claude/kill_ig_lock.ps1` to kill all 9 Chrome processes using the session path and delete the lockfile.
5. Retried `instagram_create_post` — **success**.

## Outcome

- ✅ Impact: Instagram post published with caption "Video capture test - Instagram working" using Assets/instagram_smoke_test.png
- 🧪 Tests: instagram_create_post returned status: success
- 📁 Files: .claude/kill_ig_lock.ps1 created as utility script
- 🔁 Next prompts: Run full smoke test suite; add lockfile cleanup to MCP startup
- 🧠 Reflection: Stale lockfile from a previously-opened Chrome window blocked Playwright from launching a new browser context with the same user-data-dir. Kill + lockfile removal unblocked the flow.

## Evaluation notes (flywheel)

- Failure modes observed: Playwright exitCode=21 when another process holds the user-data-dir lockfile
- Graders run and results (PASS/FAIL): Manual verification — PASS (success response from MCP)
- Prompt variant (if applicable): none
- Next experiment: Add automatic lockfile cleanup to instagram_mcp.py `_launch_browser()` before calling `launch_persistent_context`
