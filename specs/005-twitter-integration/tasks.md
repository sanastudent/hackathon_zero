# Tasks: Twitter/X Integration (Gold Tier Phase 3)

**Input**: Design documents from `/specs/005-twitter-integration/`
**Branch**: `005-twitter-integration`
**Prerequisites**: plan.md ✅, spec.md ✅, research.md ✅, data-model.md ✅, contracts/ ✅, quickstart.md ✅

**Tests**: No automated tests — manual smoke tests only (consistent with project approach).

**Organization**: Tasks grouped by user story for independent implementation and testing.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (independent files or no inter-task dependency)
- **[US#]**: Which user story this task belongs to
- All file paths are absolute from repo root

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Credential stubs, dependency install, and MCP registration. Complete before any implementation.

- [x] T001 Add Twitter API credential stubs to `.env`: `TWITTER_API_KEY=`, `TWITTER_API_SECRET=`, `TWITTER_ACCESS_TOKEN=`, `TWITTER_ACCESS_SECRET=`, `TWITTER_WATCH_INTERVAL=30`, `TWITTER_MENTION_POLLING=false`
- [x] T002 [P] Install Tweepy package: run `pip install tweepy` (or `.venv/Scripts/pip install tweepy`) and verify `import tweepy` succeeds
- [x] T003 [P] Add `twitter` MCP server entry to `.mcp.json` inside `mcpServers`: `{"command":"python","args":[".claude/twitter_mcp.py"],"env":{"PYTHONUNBUFFERED":"1","TWITTER_MENTION_POLLING":"false"}}`

**Checkpoint**: `.env` has Twitter stubs, Tweepy is installed, `.mcp.json` has twitter entry — ready for MCP server implementation.

---

## Phase 2: Foundational — Twitter MCP Server (Blocking Prerequisite)

**Purpose**: The MCP server must be complete before ANY user story can be tested end-to-end. All 5 tools, error handling, and logging are built here.

**⚠️ CRITICAL**: No user story work can begin until T010 (health-check smoke test) passes.

- [x] T004 Write `.claude/twitter_mcp.py` skeleton: file docstring, `.env` loading pattern (identical to `gmail_fastmcp.py` lines 33–48), stderr+file logging setup with `_fmt`/`_stderr_h`/`logger`/`_fh`, and `_log_action(action, target, status, ext)` helper function
- [x] T005 Implement `_get_tweepy_clients()` in `.claude/twitter_mcp.py`: returns `(tweepy.Client, tweepy.API)` tuple using OAuth 1.0a credentials from env vars; raises `ValueError` with clear message if any credential is missing or still a placeholder
- [x] T006 Implement `_resolve_user_id()` in `.claude/twitter_mcp.py`: lazy-cached function that calls `client.get_me(user_fields=["id","username"])` and stores `_USER_ID` and `_HANDLE` module globals; called by tools that need the account ID/handle
- [x] T007 Implement `twitter_check_status()` MCP tool in `.claude/twitter_mcp.py`: call `_get_tweepy_clients()` + `_resolve_user_id()`, return `{status, credentials_configured, handle, user_id, mention_polling_available, server, timestamp}`; catch `tweepy.Unauthorized` → `AUTH_INVALID`, `ValueError` → `credentials_error`; log `HEALTH | TwitterMCP | ok/error | handle:@...`
- [x] T008 Implement `twitter_post(text, media_path)` MCP tool in `.claude/twitter_mcp.py`: (1) validate `len(text) <= 280` → return `VALIDATION_ERROR` if exceeded; (2) if `media_path` non-empty, verify file exists → return `IMAGE_MISSING` if absent; (3) if media, call `v1_api.media_upload(media_path)` → get `media_id`; (4) call `client.create_tweet(text=text, media_ids=[media_id] if media_id else None)`; (5) construct tweet URL `https://twitter.com/{_HANDLE}/status/{tweet.data.id}`; (6) map all Tweepy exceptions to error codes per contracts/twitter-mcp-tools.md; log `TWEET | target | SUCCESS/FAIL | ...`
- [x] T009 [P] Implement `twitter_timeline(count)` MCP tool in `.claude/twitter_mcp.py`: call `client.get_users_tweets(id=_USER_ID, max_results=min(count,100), tweet_fields=["created_at","public_metrics"])`, build tweet list with id/text/created_at/like_count/retweet_count/url; catch 403 → `TIER_RESTRICTED`; catch 429 → `RATE_LIMITED`; return `{tweets, count, handle}`
- [x] T010 [P] Implement `twitter_search(query, count)` MCP tool in `.claude/twitter_mcp.py`: call `client.search_recent_tweets(query=query, max_results=min(count,100), tweet_fields=["created_at","author_id"], expansions=["author_id"])`, build tweet list with id/text/author_username/created_at/url; catch 403 → `TIER_RESTRICTED`; catch 429 → `RATE_LIMITED`; return `{tweets, query, count}`
- [ ] T011 Smoke-test MCP server: (1) restart Claude Code to load new `.mcp.json` entry, (2) call `twitter_check_status` tool, (3) confirm response has `status: ok` and `handle: @yourtwitterhandle`; if `credentials_error` — verify `.env` values match Twitter Developer Portal exactly

**Checkpoint**: MCP server functional with verified credentials. `twitter_check_status` returns OK. Ready for user story implementation.

---

## Phase 3: User Story 1 — Publish Approved Tweet (Priority: P1) 🎯 MVP

**Goal**: An `[APPROVED]_twitter_*.md` file placed in `Pending_Approval/` is published to Twitter/X within 60 seconds.

**Independent Test**: Place `Pending_Approval/[APPROVED]_twitter_hello_world.md` with tweet text ≤280 chars. Within 60 seconds verify: tweet appears on live Twitter/X timeline, file moves to `Done/[POSTED]_twitter_hello_world.md`, `Logs/actions.log` has `TWEET | [APPROVED]_twitter_hello_world.md | SUCCESS | url:https://twitter.com/...`

- [x] T012 Write `.claude/twitter_watcher.py` skeleton: file docstring, `_SCRIPT_DIR`/`_PROJECT_ROOT`/`_ENV_FILE` path constants, `.env` loading (identical pattern to `facebook_watcher.py` lines 36–48), `WATCH_INTERVAL` from env, all directory path constants (`NEEDS_ACTION_DIR`, `PENDING_APPROVAL_DIR`, `PROCESSED_DIR`, `ERRORS_DIR`, `LOG_FILE`), directory creation loop, logging setup with `_logger`
- [x] T013 [US1] Implement `_log_action(action, filename, status, note)` in `.claude/twitter_watcher.py`: append-only write to `Logs/actions.log` in format `YYYY-MM-DD HH:MM:SS | ACTION | FILENAME | STATUS [| note]`
- [x] T014 [US1] Implement state file helpers in `.claude/twitter_watcher.py`: `_load_state() -> dict` reads `.claude/.twitter_watcher_state.json` returning `{"seen": set, "last_mention_id": str|None, "mention_polling_enabled": bool}`; `_save_state(state)` writes state atomically
- [x] T015 [US1] Implement `_scan_approved_posts(seen)` in `.claude/twitter_watcher.py`: dual-method scan (glob `[APPROVED]_twitter_*.md` + iterdir fallback for Windows bracket literals), deduplicate by name, return unseen files only
- [x] T016 [US1] Implement `_validate_approval_prefix(path)` security gate in `.claude/twitter_watcher.py`: returns `False` and logs `SECURITY | filename | REJECTED | error:missing_APPROVED_prefix` if filename doesn't start with `[APPROVED]_`
- [x] T017 [US1] Implement `_handle_approved_post(path, state)` in `.claude/twitter_watcher.py`: call `_validate_approval_prefix()`, add to seen set, save state, log `PUBLISH | filename | DETECTED | note:skill=twitter_poster_mode2`
- [x] T018 [US1] Write complete `.claude/skills/twitter_poster.md` Mode 2 (Publish) section: Step 1 validate `[APPROVED]_` + `Platform: twitter`; Step 2 extract text and image_path from Post Content + Metadata sections; Step 3 validate text ≤280 chars (if exceeded: rename `[VALIDATION_ERROR]_`, log, STOP) and no PII; Step 4 call `twitter_post(text, media_path)` MCP; Step 5 on success append Post Confirmation block, rename `[POSTED]_`, move to `Done/`, confirm with URL; Step 6 on failure wait 60s, retry once; Step 7 on retry failure rename `[RETRY_FAILED]_`, alert user — include examples and NOTES section
- [x] T019 [US1] Add `[IMAGE_MISSING]_` handling to `.claude/skills/twitter_poster.md` Mode 2: when `twitter_post` returns `IMAGE_MISSING` error, rename file to `[IMAGE_MISSING]_twitter_*.md`, log error, alert user to fix image path and reapprove
- [x] T020 [US1] Wire approved post scanning into main polling loop in `.claude/twitter_watcher.py`: `while True` loop calling `_scan_approved_posts()` + `_handle_approved_post()` per file, with `try/except` catching all loop errors and logging before `time.sleep(WATCH_INTERVAL)`, plus `KeyboardInterrupt` exit handler
- [ ] T021 [US1] Run US1 end-to-end smoke test: (1) start watcher `python .claude/twitter_watcher.py`, (2) drop `Pending_Approval/[APPROVED]_twitter_hello_world.md`, (3) confirm within 60s: watcher logs DETECTED, Claude runs twitter_poster Mode 2, tweet posts to Twitter, file moves to Done/

**Checkpoint**: US1 complete — tweet publishing end-to-end verified.

---

## Phase 4: User Story 2 — Draft Tweet from Content Request (Priority: P2)

**Goal**: A `Needs_Action/twitter_*.md` content request file triggers a tweet draft in `Plans/` within 60 seconds.

**Independent Test**: Create `Needs_Action/twitter_product_launch.md` with topic + key points. Within 60 seconds verify: `Plans/twitter_product_launch.md` exists, tweet text is ≤280 chars, metadata shows character count + hashtag count, review checklist is present.

- [x] T022 [US2] Implement `_scan_draft_requests(seen)` in `.claude/twitter_watcher.py`: glob `Needs_Action/twitter_*.md`, skip files in subdirectories (only direct children of `NEEDS_ACTION_DIR`), skip `twitter_mention_*` files, return unseen files
- [x] T023 [US2] Implement `_handle_draft_request(path, state)` in `.claude/twitter_watcher.py`: log `DRAFT | filename | DETECTED | note:skill=twitter_poster_mode1`, move file to `Needs_Action/processed/[filename]`, add to seen, save state
- [x] T024 [US2] Add draft scanning to main polling loop in `.claude/twitter_watcher.py`: call `_scan_draft_requests()` + `_handle_draft_request()` in the `while True` loop before approved post scanning
- [x] T025 [US2] Write `.claude/skills/twitter_poster.md` Mode 1 (Draft) section prepended before Mode 2: Input from `Needs_Action/twitter_*.md`; validate topic ≥5 words (else create `Needs_Action/errors/ERROR_twitter_[slug].md` with clarification questions); extract topic/key points/tone (default: casual)/image path; generate tweet ≤280 chars with 1–3 hashtags and CTA; warn in metadata if image path specified but file not found; save to `Plans/twitter_[slug].md` with Post Content, Metadata (Platform/Topic/CharCount/Hashtags/Tone/ImagePath), and Review Checklist; log `DRAFT | filename | SUCCESS`; include examples

**Checkpoint**: US2 complete — content request → draft pipeline verified independently.

---

## Phase 5: User Story 3 — Dashboard Integration (Priority: P2)

**Goal**: `Dashboard.md` shows Twitter/X account status, last tweet preview, and pending tweet count.

**Independent Test**: Call `twitter_check_status`, then open `Dashboard.md` — verify Twitter/X Status section shows connected/error state, last tweet preview with timestamp and URL, and correct pending tweet count matching files in `Pending_Approval/`.

- [x] T026 [US3] Read current `Dashboard.md` to identify Gold Tier section, Social Media Status section, and MCP Health section for correct insertion points
- [x] T027 [US3] Add Twitter/X Status block to the Social Media / MCP Health section of `Dashboard.md`: account status (`connected` | `credentials error — check .env`), handle (e.g. `@yourhandle`), last tweet preview (first 80 chars of tweet text), last tweet timestamp and URL, pending tweets count (number of `[APPROVED]_twitter_*` files in `Pending_Approval/`); follow existing FB/IG section format
- [x] T028 [US3] Update Gold Tier Progress section in `Dashboard.md`: change Phase 3 (Twitter/X) status from `⬜ Not Started` to `🟡 In Progress` with current date

**Checkpoint**: US3 complete — dashboard shows live Twitter/X status.

---

## Phase 6: User Story 4 — Tweet Summarizer (Priority: P3)

**Goal**: The `twitter_summarizer` skill accepts long-form content and produces a ≤280-character tweet draft in `Plans/`.

**Independent Test**: Invoke `twitter_summarizer` skill with a 500-word article excerpt. Verify output in `Plans/twitter_summary_*.md` is ≤280 characters, captures the core message with a CTA, and includes character count in metadata. Test with a non-English article to verify language preservation.

- [x] T029 [US4] Write `.claude/skills/twitter_summarizer.md`: PURPOSE block (accepts long-form content, outputs tweet-length summary, feeds normal approval workflow); INPUT FORMAT (inline content or file path); INSTRUCTIONS: (1) parse and extract core message/primary insight, (2) compress to ≤280 chars preserving source language, (3) add CTA matching content tone, (4) save to `Plans/twitter_summary_[slug].md` with same structure as twitter_poster Mode 1 output (Post Content, Metadata with CharCount/Tone/ImagePath=none, Review Checklist with `→ Move to Pending_Approval/ to publish` instruction); EXAMPLES with before/after for long English article and short non-English content; NOTES on language preservation and character budget

**Checkpoint**: US4 complete — long-form content → tweet summary pipeline verified.

---

## Phase 7: User Story 5 — Mention Monitoring (Priority: P3)

**Goal**: New Twitter/X mentions are detected and surfaced as `Needs_Action/twitter_mention_*.md` files within the configured polling interval.

**Independent Test**: Send a mention to the authenticated account from another Twitter account. Within 15 minutes (default polling interval), verify `Needs_Action/twitter_mention_[timestamp].md` is created with from_handle, mention text, tweet URL, and received_at timestamp. Also verify: if `TWITTER_MENTION_POLLING=false`, no polling occurs; if API returns TIER_RESTRICTED, polling is disabled with a single warning log.

- [x] T030 [US5] Implement `twitter_get_mentions(count, since_id)` MCP tool in `.claude/twitter_mcp.py`: call `client.get_users_mentions(id=_USER_ID, max_results=min(count,100), tweet_fields=["created_at"], expansions=["author_id"], since_id=since_id)`, build mention list with id/text/from_handle/from_user_id/created_at/url; on `tweepy.Forbidden` (403) → return `{mentions:[], error:"TIER_RESTRICTED"}`; on `tweepy.TooManyRequests` → return `{mentions:[], error:"RATE_LIMITED"}`; log `MENTION | TwitterMCP | count/error`
- [x] T031 [US5] Implement `_scan_mentions(state)` in `.claude/twitter_watcher.py`: skip if `TWITTER_MENTION_POLLING` env var is not `true`; call `twitter_get_mentions(count=50, since_id=state["last_mention_id"])` MCP tool; on `TIER_RESTRICTED` response: log single warning, set `state["mention_polling_enabled"] = False`, return; for each mention: create `Needs_Action/twitter_mention_[YYYYMMDD_HHMMSS].md` with From Handle / Mention Text / Tweet URL / Received At fields; update `state["last_mention_id"]` to the `newest_id` from response; log `MENTION | [filename] | CREATED | from:@handle`
- [x] T032 [US5] Add mention polling to main loop in `.claude/twitter_watcher.py`: track `_last_mention_check` timestamp, call `_scan_mentions(state)` only when `time.time() - _last_mention_check >= MENTION_INTERVAL` (env var `TWITTER_MENTION_INTERVAL`, default 900); update `_last_mention_check` after each poll

**Checkpoint**: US5 complete — mention monitoring operational (or gracefully disabled on Free tier).

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Verification, cross-platform skill update, and final dashboard status.

- [ ] T033 Run full end-to-end smoke test per `specs/005-twitter-integration/quickstart.md`: (1) `twitter_check_status` → ok, (2) drop content request → verify draft in Plans/, (3) approve draft → verify tweet published + Done/ file + actions.log entry, (4) verify Dashboard.md shows correct last tweet info
- [x] T034 [P] Update `.claude/skills/social_content_planner.md` to add Twitter as a fourth platform option: add `twitter` column to the platform style guide table (tone: conversational/casual, length ≤280 chars, hashtags 1–3, emojis: optional 0–2, CTA: question or trending hook); add Step 5 to draft a Twitter version alongside LinkedIn/Facebook/Instagram; save to `Plans/twitter_[slug].md`
- [ ] T035 [P] Update `Dashboard.md` Gold Tier Phase 3 entry from `🟡 In Progress` to `✅ Complete` after smoke test passes

---

## Phase 9: Orchestrator & Ralph Wiggum Loop (US6–US8)

**Purpose**: Hands-free background automation — detect `twitter_*.md` files in `Needs_Action/`, auto-invoke content drafting, verify completion, retry up to 5 times, escalate on failure.

**Independent Test**: Drop `Needs_Action/twitter_auto_test.md` and take no further action. Within 60 seconds verify: a draft appears in `Plans/twitter_auto_test.md`, `Logs/orchestrator.log` shows `DETECTED`, `ATTEMPT_1`, and `VERIFIED` entries. Then drop an invalid/empty file and verify: 5 iteration attempts logged, file moved to `Needs_Action/errors/`, `MAX_RETRIES_EXCEEDED` logged.

- [x] T036 [US6] Create `.claude/orchestrator.py` skeleton: file docstring, `_SCRIPT_DIR`/`_PROJECT_ROOT` path constants, `.env` loading (same pattern as `twitter_watcher.py`), `NEEDS_ACTION_DIR`/`PLANS_DIR`/`DONE_DIR`/`ERRORS_DIR` constants, directory creation loop, logging setup writing to `Logs/orchestrator.log` in format `YYYY-MM-DD HH:MM:SS | ORCHESTRATOR | filename | action | detail`
- [x] T037 [US6] Implement folder monitoring in `.claude/orchestrator.py`: use `watchdog` (`pip install watchdog`) `Observer` + `FileSystemEventHandler` to watch `Needs_Action/` for `on_created` events matching `twitter_*.md` pattern; on event, call `_queue_file(path)` to add to a thread-safe `queue.Queue`; log `DETECTED | filename | queued` on each detection
- [x] T038 [US6] Implement Claude subprocess spawn in `.claude/orchestrator.py`: `_spawn_claude(filepath, context="")` function builds a prompt string `"Process {filepath} using twitter_poster skill{context_suffix}"`, invokes `subprocess.run(["claude", "-p", prompt], capture_output=True, text=True, timeout=120)`, returns `(returncode, stdout, stderr)`; log `ATTEMPT_{n} | filename | spawned` before call and `ATTEMPT_{n} | filename | returncode:{rc}` after
- [x] T039 [US6,US7] Implement Ralph Wiggum Loop in `.claude/orchestrator.py`: `_process_file(filepath)` iterates up to `MAX_ITERATIONS=5`; each iteration: (1) build context from previous stdout if iteration > 1, (2) call `_spawn_claude(filepath, context)`, (3) call `_verify_completion(filepath)` — returns True if matching basename found in `Plans/` or `Done/`; if verified: log `VERIFIED | filename | iteration:{n}`, break loop; if not verified after all iterations: escalate
- [x] T040 [US7] Implement iteration counter and escalation in `.claude/orchestrator.py`: after 5 failed iterations, call `_escalate(filepath)` — moves original file to `Needs_Action/errors/[filename]` using `shutil.move`, appends error summary block to the moved file, logs `MAX_RETRIES_EXCEEDED | filename | escalated_to:errors/`; ensure escalated files are never re-queued by checking `errors/` prefix before queuing
- [x] T041 [US6] Integrate with `twitter_poster` skill in `_spawn_claude()`: prompt must explicitly reference the skill name (`twitter_poster`) and the file path so Claude routes to the correct skill; include example prompt format in code comments: `"Please process {path} using the twitter_poster skill (Mode 1 - Draft)"`
- [x] T042 [US6,US7,US8] Add comprehensive logging to `.claude/orchestrator.py`: log `STARTED | orchestrator | monitoring:{NEEDS_ACTION_DIR}` at startup; `IDLE | orchestrator | waiting` every 60s when queue is empty; `QUEUE_SIZE | orchestrator | count:{n}` when file enters queue; `COMPLETE | filename | total_iterations:{n}` on success; `ERROR | filename | exception:{e}` on unexpected exceptions; all to `Logs/orchestrator.log`
- [ ] T043 [US6,US7,US8] Run end-to-end smoke test: (1) `pip install watchdog` ✅ done, (2) start orchestrator `python .claude/orchestrator.py`, (3) drop `Needs_Action/twitter_smoke_test.md` with valid topic, (4) verify within 60s: `Logs/orchestrator.log` shows DETECTED + ATTEMPT_1 + VERIFIED, draft appears in `Plans/`, (5) restart orchestrator and verify existing `Plans/` file is NOT reprocessed (dedup guard), (6) drop empty file and verify 5-attempt escalation to `Needs_Action/errors/`

**Checkpoint**: US6–US8 complete — hands-free file-to-draft automation verified with retry loop and escalation.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Requires Setup complete — **BLOCKS all user stories**
- **User Stories (Phase 3–7)**: All depend on Foundational (Phase 2) completion
  - US1 (P1) → US2 (P2) → US3 (P2) → US4 (P3) → US5 (P3) sequential by priority
  - US4 (summarizer) has soft dependency on US2 (draft pipeline patterns)
  - US5 (mentions) has soft dependency on US1 (MCP server + watcher loop)
- **Polish (Phase 8)**: Depends on all desired user stories complete
- **Orchestrator (Phase 9)**: Depends on Phase 2 (MCP server) and Phase 4 (US2 draft pipeline) complete — orchestrator drives the same `twitter_poster` skill that US2 implements manually

### User Story Dependencies

- **US1 (P1)**: Can start after Foundational (Phase 2). No story dependencies.
- **US2 (P2)**: Can start after Foundational. Independent of US1 but reuses watcher file.
- **US3 (P2)**: Can start after Foundational. Reads twitter_check_status and file counts only.
- **US4 (P3)**: Can start after US2 is complete (reuses draft output structure).
- **US5 (P3)**: Can start after US1 is complete (reuses twitter_get_mentions tool + watcher loop).
- **US6–US8 (Phase 9)**: Can start after US2 is complete (orchestrator drives the same draft pipeline). Independent of US3–US5.

### Within Each User Story

- Watcher functions → Watcher loop integration → Skill file → Smoke test
- All functions in same file are sequential within that story
- Skill files are independent of watcher files: can be [P] at the phase level

### Parallel Opportunities (Single Developer)

- **Phase 1**: T002 and T003 in parallel (pip install + mcp.json edit while T001 is done)
- **Phase 2**: T009 and T010 (timeline + search tools, same file, independent sections)
- **Phase 8**: T034 and T035 can run in parallel (different files)

---

## Parallel Example: Phase 2 Foundation

```
# These two tools can be written in parallel (independent function bodies):
T009: Implement twitter_timeline in .claude/twitter_mcp.py
T010: Implement twitter_search in .claude/twitter_mcp.py

# All other Phase 2 tasks are sequential (each builds on previous)
```

## Parallel Example: US1 + US2 (with two developers)

```
# After T020 (US1 watcher loop), two developers can work simultaneously:
Dev A: T022 _scan_draft_requests (US2, watcher file)
Dev B: T025 twitter_poster.md Mode 1 (US2, skill file — different file from watcher)
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001–T003)
2. Complete Phase 2: Foundational MCP server (T004–T011)
3. Complete Phase 3: User Story 1 (T012–T021)
4. **STOP and VALIDATE**: Confirm approved tweet posts end-to-end
5. Demonstrate MVP: working Twitter publishing with approval gate

### Incremental Delivery

1. Setup + Foundation → MCP server verified (T001–T011)
2. Add US1 → tweet publishing live (T012–T021) **← MVP**
3. Add US2 → content request → draft pipeline (T022–T025)
4. Add US3 → dashboard visible (T026–T028)
5. Add US4 → summarizer for long-form content (T029)
6. Add US5 → mention monitoring (T030–T032)
7. Polish + final dashboard update (T033–T035)
8. Add orchestrator + Ralph Wiggum Loop (T036–T043) **← hands-free automation**

---

## Task Count Summary

| Phase | Tasks | Story |
|-------|-------|-------|
| Phase 1: Setup | T001–T003 | — |
| Phase 2: Foundational | T004–T011 | — |
| Phase 3: US1 — Publish Tweet | T012–T021 | US1 (P1) |
| Phase 4: US2 — Draft Tweet | T022–T025 | US2 (P2) |
| Phase 5: US3 — Dashboard | T026–T028 | US3 (P2) |
| Phase 6: US4 — Summarizer | T029 | US4 (P3) |
| Phase 7: US5 — Mentions | T030–T032 | US5 (P3) |
| Phase 8: Polish | T033–T035 | — |
| Phase 9: Orchestrator & Ralph Wiggum | T036–T043 | US6–US8 |
| **Total** | **43 tasks** | |

---

## Notes

- No automated tests — manual smoke tests at each checkpoint
- Watcher pattern follows `facebook_watcher.py` exactly (dedupe, dual glob, state JSON)
- MCP server pattern follows `gmail_fastmcp.py` exactly (FastMCP, .env loading, stderr logging)
- Skill files follow `facebook_poster.md` exactly (Mode 1 Draft + Mode 2 Publish + EXAMPLES + NOTES)
- Twitter is API-based — no Playwright, no browser, no `Secure/` session directory
- Character limit (280) enforced in both MCP tool AND skill — double-gated
- `[P]` tasks = different files or independent functions with no inter-task dependency
- Commit after each checkpoint (T011, T021, T025, T028, T029, T032, T035)
- Stop at any checkpoint to validate the story independently before continuing
