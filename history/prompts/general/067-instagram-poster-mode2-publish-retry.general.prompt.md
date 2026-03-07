---
id: "067"
title: Instagram Poster Mode 2 Publish With Retry
stage: general
date: 2026-03-08
surface: agent
model: claude-sonnet-4-6
feature: none
branch: 005-twitter-integration
user: User
command: instagram_poster Mode 2
labels: ["instagram","publish","automation","retry"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - Pending_Approval/[APPROVED]_instagram_watcher_test.md (read, updated, moved)
  - Done/[POSTED]_instagram_watcher_test.md (created via move)
tests:
  - instagram_check_status: session_valid=true
  - instagram_create_post attempt 1: FAIL (DOM change - file upload input not found)
  - instagram_create_post attempt 2: SUCCESS
---

## Prompt

Use instagram_poster Mode 2 on Pending_Approval/[APPROVED]_instagram_watcher_test.md

## Response snapshot

Executed instagram_poster Mode 2 (Publish) workflow:
1. Validated [APPROVED]_ prefix, Platform: instagram, image path, char count
2. Checked Instagram MCP status — session valid
3. First call to instagram_create_post: FAIL — "Could not find file upload input. Instagram DOM may have changed."
4. Retry (Step 5): instagram_create_post called again — SUCCESS
5. Added Post Confirmation block to file
6. Renamed [APPROVED]_ → [POSTED]_ and moved to Done/

Log: RETRY | instagram_watcher_test.md | SUCCESS

## Outcome

- ✅ Impact: Instagram post published live on retry; file archived to Done/
- 🧪 Tests: attempt 1 FAIL (DOM), attempt 2 PASS
- 📁 Files: Done/[POSTED]_instagram_watcher_test.md
- 🔁 Next prompts: Investigate Instagram MCP file upload selector stability
- 🧠 Reflection: DOM instability on Instagram file upload is a recurring risk; retry logic caught it

## Evaluation notes (flywheel)

- Failure modes observed: Instagram DOM change broke file upload input selector on first attempt
- Graders run and results (PASS/FAIL): instagram_create_post attempt 1 FAIL, attempt 2 PASS
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): update Instagram MCP upload selector to be more resilient
