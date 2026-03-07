---
id: 058
title: Twitter Orchestrator Plan Update
stage: plan
date: 2026-03-05
surface: agent
model: claude-sonnet-4-6
feature: twitter-integration
branch: 005-twitter-integration
user: User
command: /sp.plan --update --feature "twitter-integration"
labels: ["plan", "twitter", "orchestrator", "ralph-wiggum-loop", "watchdog", "phase-9"]
links:
  spec: specs/005-twitter-integration/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/005-twitter-integration/plan.md
  - specs/005-twitter-integration/tasks.md
  - specs/005-twitter-integration/research.md
tests:
  - "T043: end-to-end smoke test — file drop → DETECTED → ATTEMPT_1 → VERIFIED → Plans/"
  - "T043: escalation test — empty file → 5 attempts → Needs_Action/errors/"
  - "T043: dedup guard — restart orchestrator, existing Plans/ file not reprocessed"
---

## Prompt

--update --feature "twitter-integration"

## ADD THESE PHASES TO EXISTING PLAN:

### Phase 9: Orchestrator & Ralph Wiggum
- T036: Create orchestrator.py skeleton
- T037: Implement folder monitoring (watchdog)
- T038: Add Claude subprocess spawn
- T039: Implement Ralph Wiggum retry loop
- T040: Add iteration counter and escalation
- T041: Integrate with twitter_poster skill
- T042: Add logging to Logs/orchestrator.log
- T043: Test end-to-end: file drop → auto-process → Done/

## Response snapshot

**plan.md** restored (setup-plan.ps1 had overwritten it with blank template) and extended:
- Summary updated to mention orchestrator + Ralph Wiggum Loop
- Technical Context: added `watchdog` v4.x dependency, `Logs/orchestrator.log`, `MAX_ITERATIONS=5` constraint
- Constitution Check: updated Principle I note (orchestrator handles drafting only, not publishing) and Principle IV (new orchestrator.log)
- Project Structure: added `orchestrator.py` to `.claude/`, `Logs/orchestrator.log`, `Needs_Action/errors/`
- Key Architecture Decision #7: orchestrator design — watchdog monitoring, subprocess invocation, Ralph Wiggum Loop re-injection, dedup guard, log format

**tasks.md** extended:
- Phase 9 inserted before Dependencies section (T036–T043, 8 tasks, US6–US8)
- T036: orchestrator.py skeleton + logging setup
- T037: watchdog Observer + FileSystemEventHandler + queue
- T038: _spawn_claude() subprocess with capture_output
- T039: Ralph Wiggum Loop (_process_file, _verify_completion)
- T040: escalation (_escalate, shutil.move to errors/, MAX_RETRIES_EXCEEDED log)
- T041: twitter_poster skill integration in prompt
- T042: comprehensive logging (STARTED, IDLE, QUEUE_SIZE, COMPLETE, ERROR)
- T043: end-to-end smoke test (valid file + escalation + dedup guard)
- Dependencies updated: Phase 9 depends on Phase 2 + Phase 4
- Task count updated: 35 → 43

**research.md** extended:
- Decision 8: watchdog vs polling — event-driven chosen for zero idle CPU
- Decision 9: Claude subprocess invocation via CLI `-p` flag
- Decision 10: Ralph Wiggum Loop re-injection — previous stdout appended to retry prompt

## Outcome

- ✅ Impact: plan.md restored and extended with orchestrator architecture; tasks.md has 8 new concrete tasks (T036–T043) for Phase 9; research.md captures 3 new technology decisions.
- 🧪 Tests: T043 covers 3 scenarios — happy path, escalation, dedup guard.
- 📁 Files: plan.md, tasks.md, research.md
- 🔁 Next prompts: /sp.implement to execute T036–T043; or /sp.tasks to regenerate tasks if needed
- 🧠 Reflection: setup-plan.ps1 wiped existing plan.md — for update flows, the script should detect existing content before overwriting. Restored from in-context Read before template was applied.

## Evaluation notes (flywheel)

- Failure modes observed: setup-plan.ps1 overwrote existing plan.md with blank template when called with no --update guard. Mitigation: read file before running script on existing features.
- Graders run and results (PASS/FAIL): constitution check re-evaluated PASS (orchestrator is drafting-only, no bypass of approval gate).
- Prompt variant (if applicable): --update flag on /sp.plan
- Next experiment: add --update flag support to setup-plan.ps1 to skip template copy when plan.md already exists.
