---
id: 057
title: Twitter Orchestrator Spec Update
stage: spec
date: 2026-03-05
surface: agent
model: claude-sonnet-4-6
feature: twitter-integration
branch: 005-twitter-integration
user: User
command: /sp.specify --update --feature "twitter-integration"
labels: ["spec", "twitter", "orchestrator", "ralph-wiggum-loop", "automation"]
links:
  spec: specs/005-twitter-integration/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/005-twitter-integration/spec.md
  - specs/005-twitter-integration/checklists/requirements.md
tests:
  - "User Story 6: auto-orchestration within 60s of file drop"
  - "User Story 7: 5-iteration Ralph Wiggum Loop with escalation to Needs_Action/errors/"
  - "User Story 8: idle background process management"
---

## Prompt

--update --feature "twitter-integration"

## ADD THESE REQUIREMENTS TO EXISTING TWITTER SPEC:

### 4. Orchestrator Integration
- Create `.claude/orchestrator.py` that runs in background
- Monitors `Needs_Action/` for `twitter_*.md` files
- When new file detected → Launch Claude subprocess
- Claude processes file using twitter_poster skill
- Ralph Wiggum loop ensures task completion (max 5 iterations)
- Move to `Done/` only after verification
- Log all orchestrator actions to `Logs/orchestrator.log`

### 5. Ralph Wiggum Loop Implementation
- Claude subprocess receives: "Process Needs_Action/twitter_*.md"
- After each attempt, check if file is in `Done/`
- If not → re-inject prompt with previous output
- Max iterations: 5, then escalate to `Needs_Action/errors/`
- Log each iteration attempt

### 6. Auto-Start/Stop Mechanism
- Orchestrator starts with system (or manually)
- When no files → idle, low CPU
- On file detect → spawn Claude
- After completion → kill Claude process
- Ready for next file

## Response snapshot

Added to `specs/005-twitter-integration/spec.md`:
- **User Story 6** — Automatic Orchestration of Content Requests (P1): file-drop triggers hands-free drafting; logged to orchestrator.log.
- **User Story 7** — Completion Verification Loop / Ralph Wiggum Loop (P1): up to 5 context-enriched re-attempts; escalation to `Needs_Action/errors/` on exhaustion.
- **User Story 8** — Background Process Management (P2): long-lived idle process; activates on file arrival; releases resources on completion.
- New edge cases: crash recovery, duplicate processing guard, simultaneous instance prevention.
- New FRs: FR-024–037 covering orchestration service, verification loop, and process management.
- New key entities: Orchestration Service, Orchestrator Log Entry, Verification Loop State, Escalated Request.
- New success criteria: SC-010–016.
- New assumptions: filesystem co-location, sequential processing, optional auto-start.
- Checklist updated with 2026-03-05 amendment note.

## Outcome

- ✅ Impact: spec now fully captures automated orchestration, 5-iteration verification loop, and background process management for the Twitter integration.
- 🧪 Tests: 3 new independent tests added (Stories 6–8) with concrete observable outcomes.
- 📁 Files: specs/005-twitter-integration/spec.md, specs/005-twitter-integration/checklists/requirements.md
- 🔁 Next prompts: /sp.plan to update architecture plan; /sp.tasks to generate orchestrator tasks
- 🧠 Reflection: The "Ralph Wiggum Loop" is preserved as a named concept in User Story 7; implementation will live in .claude/orchestrator.py (tracked in plan/tasks, not spec).

## Evaluation notes (flywheel)

- Failure modes observed: none — update was straightforward extension of existing spec structure.
- Graders run and results (PASS/FAIL): checklist re-validated PASS after additions.
- Prompt variant (if applicable): --update flag on /sp.specify
- Next experiment: verify /sp.plan correctly picks up new FR-024–037 categories.
