---
id: "065"
title: Instagram Poster Mode 1 Missing Image Error
stage: general
date: 2026-03-08
surface: agent
model: claude-sonnet-4-6
feature: none
branch: 005-twitter-integration
user: User
command: instagram_poster Mode 1
labels: ["instagram","draft","error","missing-image"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - Needs_Action/instagram_test-post-from-watcher.md (created)
  - Needs_Action/errors/ERROR_instagram_test-post-from-watcher.md (created)
tests:
  - image_path_validation: FAIL (missing_image_path)
---

## Prompt

Use instagram_poster Mode 1 to create draft with content "Test post from Instagram watcher"

## Response snapshot

Executed instagram_poster Mode 1 (Draft) workflow:
1. Created content request file in Needs_Action/
2. Validated Image Path field — empty/missing
3. Per skill spec: Instagram posts always require an image — no exceptions
4. Created error file in Needs_Action/errors/ERROR_instagram_test-post-from-watcher.md
5. STOPPED — no draft created
6. Informed user to supply an image path and resubmit

Log: DRAFT | instagram_test-post-from-watcher.md | FAIL | error:missing_image_path

## Outcome

- ✅ Impact: Correct error routing applied; draft blocked as required by skill spec
- 🧪 Tests: image_path_validation FAIL (expected — no image provided)
- 📁 Files: Needs_Action/errors/ERROR_instagram_test-post-from-watcher.md
- 🔁 Next prompts: User to provide image path and resubmit
- 🧠 Reflection: Skill correctly enforces image-required constraint for Instagram

## Evaluation notes (flywheel)

- Failure modes observed: user did not supply image path with content request
- Graders run and results (PASS/FAIL): image_path_validation FAIL (correct behavior)
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): resubmit with valid image path to test happy path
