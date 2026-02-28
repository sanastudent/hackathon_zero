---
id: 013
title: Search Existing Gmail Email Skills
stage: general
date: 2026-02-24
surface: agent
model: claude-sonnet-4-6
feature: search-existing-skills
branch: 002-silver-tier
user: User
command: /sp.implement
labels: ["gmail","email","skills","search","report","no-code"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files: []
tests: []
---

## Prompt

--feature "search-existing-skills"

## TASK:
Search the project for existing Gmail/email related skills.
[...search-only, no code creation...]

## Response snapshot

Found 3 Gmail/email skills in `.claude/skills/`. Full report delivered below (see main response).
No files were created or modified.

## Outcome

- ✅ Impact: All 3 email/Gmail skills identified and documented with purpose, input, output
- 🧪 Tests: Search-only task; no tests run
- 📁 Files: No files created or modified
- 🔁 Next prompts: Use gmail_email_handler.md for end-to-end pipeline; use email_sender.md for send-only; use email_draft_responder.md for draft-only (Bronze)
- 🧠 Reflection: gmail_email_handler.md is the most comprehensive — it covers the full pipeline from Needs_Action/ through approval to sending

## Evaluation notes (flywheel)

- Failure modes observed: None
- Graders run and results (PASS/FAIL): N/A (search task)
- Prompt variant (if applicable): sp.implement as search/report task
- Next experiment: N/A
