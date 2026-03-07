---
id: 059
title: Twitter Orchestrator Implementation
stage: green
date: 2026-03-05
surface: agent
model: claude-sonnet-4-6
feature: twitter-integration
branch: 005-twitter-integration
user: User
command: /sp.implement --feature "twitter-orchestrator"
labels: ["green", "twitter", "orchestrator", "ralph-wiggum-loop", "watchdog", "phase-9"]
links:
  spec: specs/005-twitter-integration/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - .claude/orchestrator.py
  - Dashboard.md
  - specs/005-twitter-integration/tasks.md
tests:
  - "python -c 'import ast; ast.parse(open(\".claude/orchestrator.py\").read())' → syntax OK"
  - "python -c 'import watchdog' → OK (watchdog 6.0.0 installed)"
  - "T043: manual smoke test pending — start orchestrator, drop twitter_*.md, verify Plans/ output"
---

## Prompt

--feature "twitter-orchestrator"

## TASK:
Add orchestrator and Ralph Wiggum loop to Twitter integration.

## REQUIREMENTS:
1. Create `.claude/orchestrator.py`
2. Monitor `Needs_Action/` for `twitter_*.md`
3. On new file, launch Claude subprocess with:
   "Use twitter_poster skill to process <filename>"
4. Implement Ralph Wiggum:
   - Check if file moved to Done/
   - If not, retry up to 5 times
   - Log each attempt
5. After max retries, move to Needs_Action/errors/
6. Update Dashboard.md with orchestrator status
7. Add logging to Logs/orchestrator.log

## Response snapshot

Created `.claude/orchestrator.py` (280 lines) implementing all T036–T042:

**Architecture**:
- `.env` loading (identical to twitter_watcher.py)
- Constants: MAX_ITERATIONS=5, CLAUDE_TIMEOUT=120, IDLE_LOG_INTERVAL=60 (all env-overridable)
- `_log_orch(filename, action, detail)` → appends to Logs/orchestrator.log
- `_verify_completion(filepath)` → checks Plans/ (exact + stem glob) and Done/ (stem glob)
- `_spawn_claude(filepath, iteration, prev_output)` → subprocess.run(["claude", "-p", prompt])
  - Iteration 1: base prompt with twitter_poster skill reference
  - Iteration 2+: base prompt + "Previous attempt output: {excerpt[:500]}"
  - Handles TimeoutExpired (-1) and FileNotFoundError (-2) cleanly
- `_escalate(filepath, attempts)` → appends error block + shutil.move to errors/
- `_process_file(filepath)` → Ralph Wiggum Loop (MAX_ITERATIONS) with 2s settle delay between attempt and verify
- `_TwitterRequestHandler(FileSystemEventHandler)` → on_created → queue.Queue
- `_worker()` → daemon thread pulls from queue, calls _process_file
- `main()` → starts worker thread + watchdog Observer + idle heartbeat loop

**Guards implemented**:
- Mention file skip (twitter_mention_*)
- errors/ path skip
- Dedup guard (Plans/Done/ check before first attempt)
- Queue size logged on each detection

**Dashboard.md updated**:
- Header date 2026-03-04 → 2026-03-05
- Service Status: Twitter Orchestrator line added (✅ Ready)
- Gold Phase 3 table: orchestrator row added
- Twitter/X Status: Orchestrator Status sub-table added
- Recent Activity: 2026-03-05 entry added
- Phase 3 stats: 35 → 43 tasks, added "1 orchestrator"

**tasks.md updated**: T036–T042 marked [x]; T043 smoke test remains [ ] (manual)

**watchdog 6.0.0** installed via pip.

## Outcome

- ✅ Impact: fully automated hands-free Twitter content drafting pipeline implemented. Drop a twitter_*.md file in Needs_Action/ → orchestrator auto-detects → spawns Claude with twitter_poster skill → verifies Plans/ output → up to 5 retries with context re-injection → escalates to errors/ on exhaustion.
- 🧪 Tests: syntax OK, imports OK. T043 manual smoke test remains for user to run after adding Twitter credentials.
- 📁 Files: .claude/orchestrator.py (new), Dashboard.md (updated), tasks.md (T036-T042 checked)
- 🔁 Next prompts: Run T043 smoke test: `python .claude/orchestrator.py`, then drop a test file
- 🧠 Reflection: Used watchdog Observer (event-driven, zero idle CPU) + daemon worker thread pattern — clean separation between detection (observer thread) and processing (worker thread). Ralph Wiggum Loop uses 2s settle delay before verifying filesystem state.

## Evaluation notes (flywheel)

- Failure modes observed: none during implementation. Potential runtime issue: if `claude` CLI is not in PATH, _spawn_claude returns (-2, "", "claude_not_found") and the loop retries all 5 times before escalating — acceptable behavior.
- Graders run and results (PASS/FAIL): syntax check PASS, import check PASS.
- Prompt variant (if applicable): /sp.implement with explicit requirements list
- Next experiment: add a `--dry-run` flag to orchestrator.py that logs what would be processed without spawning Claude subprocess.
