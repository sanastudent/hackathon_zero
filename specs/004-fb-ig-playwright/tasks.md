# Tasks: Facebook & Instagram Playwright Integration (Gold Tier Phase 2)

**Input**: Design documents from `/specs/004-fb-ig-playwright/`
**Branch**: `004-fb-ig-playwright`
**Date**: 2026-02-26
**Total Tasks**: 49 | **User Stories**: 5 | **Parallel Opportunities**: 18

---

## Format: `[ID] [P?] [Story?] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[US#]**: User story this task belongs to
- Tests are **not requested** — no TDD tasks included

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Create session directories, verify dependencies, confirm the shared Playwright+FastMCP pattern is available.

- [X] T001 Create `Secure/facebook_session/` directory (mirrors `Secure/whatsapp_session/`)
- [X] T002 [P] Create `Secure/instagram_session/` directory
- [X] T003 [P] Verify `mcp[cli]`, `playwright`, and Chromium are installed; document install commands in `specs/004-fb-ig-playwright/quickstart.md` under "Pre-requisites"
- [X] T004 [P] Create `Logs/facebook_debug.log` and `Logs/instagram_debug.log` placeholder files (prevent FileNotFoundError on first launch)

**Checkpoint**: Directories exist; dependencies confirmed; log placeholders present.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Extract and document shared utilities referenced by both MCP servers. No new files — these patterns come from `whatsapp_fastmcp.py` and must be confirmed available before use.

**⚠️ CRITICAL**: Both MCP servers (Phases 3 & 4) depend on these patterns being confirmed.

- [X] T005 Read `.claude/whatsapp_fastmcp.py` lines 135–175 and confirm `log_action()`, `_check_playwright()`, `_has_existing_session()`, `_clear_stale_locks()`, `_kill_conflicting_processes()`, and `_save_and_verify_session()` — document the exact signatures in `specs/004-fb-ig-playwright/research.md` under "Confirmed Shared Utilities" (for copy-paste accuracy in T010 and T016)
- [X] T006 [P] Confirm `launch_persistent_context(user_data_dir=str(session_dir), headless=..., args=[...])` pattern in `.claude/whatsapp_fastmcp.py` lines 490–535 — note the exact `launch_args_full` and `launch_args_minimal` flag lists in research.md
- [X] T007 [P] Confirm the 4-attempt browser launch strategy and `_on_context_closed` reconnect handler pattern in `.claude/whatsapp_fastmcp.py` lines 490–590 — document the `last_exc` loop structure in research.md
- [X] T008 [P] Confirm background task startup sequence (`_periodic_save_task`, `_connection_monitor_task`, `_keepalive_task`) and `AUTO_INIT_BROWSER` trigger in `.claude/whatsapp_fastmcp.py` — document in research.md
- [X] T009 [P] Confirm `FastMCP` server instantiation pattern (`mcp = FastMCP("name")`, `@mcp.tool()` decorator, `mcp.run()`) in `.claude/whatsapp_fastmcp.py` — document the exact boilerplate in research.md

**Checkpoint**: All shared utility signatures documented in research.md. Phase 3 & 4 can proceed in parallel.

---

## Phase 3: User Story 1 — Facebook One-Time Login Setup (Priority: P1) 🎯 MVP

**Goal**: Create a fully working `facebook_mcp.py` MCP server and `setup_facebook.ps1` setup script. A user can run the setup script once, log in via browser, and have the session persist for future headless use.

**Independent Test**: Run `setup_facebook.ps1` → browser opens to `facebook.com` → log in manually → verify `Secure/facebook_session/session_state.json` exists and is > 100 bytes → restart script → browser skips login → `facebook_check_status` returns `session_valid: true`.

### Implementation for User Story 1 — Facebook

- [X] T010 [US1] Create `.claude/facebook_mcp.py`: copy structure from `whatsapp_fastmcp.py`; replace module-level constants — `SESSION_PATH` → `Secure/facebook_session/`, `logger` name → `facebook_mcp`, `LOG_FILE` → `Logs/actions.log`, `DEBUG_LOG` → `Logs/facebook_debug.log`; replace all `log_action("WHATSAPP", ...)` calls with `log_action("FACEBOOK", ...)`; remove `KEYWORDS` env var and keyword-related globals; update docstring to describe Facebook tools
- [X] T011 [US1] In `.claude/facebook_mcp.py`: implement `_has_existing_session()` using `"facebook" in c.get("domain","")` cookie domain filter (replacing WhatsApp's `"whatsapp"` filter); update `SESSION_STATE_FILE` path to match new `SESSION_PATH`
- [X] T012 [US1] In `.claude/facebook_mcp.py`: implement `_get_page()` with Facebook-specific navigation — replace `goto("https://web.whatsapp.com")` with `goto("https://www.facebook.com")`; implement 4-method login detection: (1) `[aria-label="Facebook"]` nav header, (2) `[data-testid="royal_blue_bar"]`, (3) `[role="navigation"]`, (4) URL contains `facebook.com` but not `login`; replace WhatsApp post-navigation 60s polling loop with Facebook login detection loop using these 4 selectors
- [X] T013 [US1] In `.claude/facebook_mcp.py`: implement `@mcp.tool() async def facebook_login()` — call `_get_page()`, trigger `_wait_for_login_and_save()` (new function replacing `_wait_for_qr_scan_and_save`), return status dict with `status`, `session_saved`, `cookies_count`, `session_file`, `message` fields as per `contracts/mcp-tools.md`
- [X] T014 [US1] In `.claude/facebook_mcp.py`: implement `@mcp.tool() async def facebook_check_status()` — call `_verify_session()` (disk-only check, no browser needed), check `_browser is not None`, compute `dashboard_status` as `"active"` / `"login_pending"` / `"error"`; return full status dict per contract; this tool MUST work even when browser is not running
- [X] T015 [US1] Create `.claude/setup_facebook.ps1`: copy `setup_whatsapp.ps1`; replace title with "Facebook MCP - One-Command Setup"; replace `$ServerScript` with `facebook_mcp.py`, `$SessionDir` with `Secure\facebook_session`, `$DebugLog` with `Logs\facebook_debug.log`; replace WhatsApp cookie domain check `$_.domain -match "whatsapp"` with `$_.domain -match "facebook"`; replace QR scan instructions with Facebook email/password login instructions; keep all 5 steps and env var structure identical

**Checkpoint (US1-Facebook)**: `setup_facebook.ps1` runs, browser opens, login detected, `session_state.json` ≥ 100 bytes, `facebook_check_status` returns `session_valid: true`.

---

## Phase 4: User Story 1 — Instagram One-Time Login Setup (Priority: P1) [P with Phase 3]

**Goal**: Create `instagram_mcp.py` and `setup_instagram.ps1` using the same pattern as Phase 3.

**Independent Test**: Run `setup_instagram.ps1` → browser opens to `instagram.com` → log in manually → verify `Secure/instagram_session/session_state.json` exists and is > 100 bytes → restart → browser skips login → `instagram_check_status` returns `session_valid: true`.

### Implementation for User Story 1 — Instagram

- [X] T016 [US1] Create `.claude/instagram_mcp.py`: same copy-and-substitute as T010 but for Instagram — `SESSION_PATH` → `Secure/instagram_session/`, logger name → `instagram_mcp`, `DEBUG_LOG` → `Logs/instagram_debug.log`; all `log_action("WHATSAPP", ...)` → `log_action("INSTAGRAM", ...)`; update docstring
- [X] T017 [US1] In `.claude/instagram_mcp.py`: implement `_has_existing_session()` using `"instagram" in c.get("domain","")` cookie domain filter
- [X] T018 [US1] In `.claude/instagram_mcp.py`: implement `_get_page()` with Instagram-specific navigation — `goto("https://www.instagram.com")`; implement 4-method login detection: (1) `[aria-label="Home"] svg` (home icon), (2) `nav [role="link"]` elements present, (3) URL does NOT contain `/accounts/login/`, (4) `section[aria-label*="Stories"]` present; replace WhatsApp post-navigation polling loop with Instagram login detection loop
- [X] T019 [US1] In `.claude/instagram_mcp.py`: implement `@mcp.tool() async def instagram_login()` — same structure as `facebook_login()` with Instagram-specific messaging; return status dict per contract
- [X] T020 [US1] In `.claude/instagram_mcp.py`: implement `@mcp.tool() async def instagram_check_status()` — same structure as `facebook_check_status()`; compute `dashboard_status`; works without running browser
- [X] T021 [US1] Create `.claude/setup_instagram.ps1`: copy `setup_facebook.ps1`; replace "Facebook" → "Instagram" in all titles, paths, and instructions; `$ServerScript` → `instagram_mcp.py`, `$SessionDir` → `Secure\instagram_session`, `$DebugLog` → `Logs\instagram_debug.log`; cookie domain check → `$_.domain -match "instagram"`; login instructions → "Log into your Instagram account"

**Checkpoint (US1-Instagram)**: `setup_instagram.ps1` runs, browser opens, login detected, `session_state.json` ≥ 100 bytes, `instagram_check_status` returns `session_valid: true`.

---

## Phase 5: User Story 2 — Draft Content (Priority: P2)

**Goal**: Watcher detects a `Needs_Action/facebook_*.md` or `Needs_Action/instagram_*.md` file and creates a platform-appropriate draft in `Plans/` within 60 seconds. Instagram requests without an image path route to `Needs_Action/errors/`.

**Independent Test**: Create `Needs_Action/facebook_test_topic.md` with topic and key points → verify `Plans/facebook_test_topic.md` appears within 60s with ≤63,206 chars, 2–3 hashtags, casual tone. Then create `Needs_Action/instagram_no_image.md` without `Image Path:` field → verify error file in `Needs_Action/errors/`.

### Implementation for User Story 2

- [X] T022 [US2] Create `.claude/skills/facebook_poster.md` — **Mode 1 (Draft)** section: read `Needs_Action/facebook_*.md`; extract topic, key points, audience, tone (default: conversational); validate topic present (else move to errors/); generate post with casual tone, 2–3 hashtags, CTA, ≤63,206 chars; save to `Plans/facebook_[topic-slug].md` with metadata block (Platform: facebook, Character Count: X/63206, Hashtags: N, Tone: Conversational, Image Path: optional); log `DRAFT | [filename] | SUCCESS`; follow exact structure of `linkedin_poster.md` Mode 1
- [X] T023 [P] [US2] Create `.claude/skills/instagram_poster.md` — **Mode 1 (Draft)** section: read `Needs_Action/instagram_*.md`; validate `Image Path:` field present and non-empty (if missing → move to `Needs_Action/errors/ERROR_instagram_[slug].md` with "image_path required" message, log `DRAFT | [filename] | FAIL | error:missing_image_path`); generate caption ≤2,200 chars with 5–10 hashtags, emojis, visual/storytelling tone, CTA; save to `Plans/instagram_[topic-slug].md` with metadata block (Platform: instagram, Character Count: X/2200, Hashtags: N, Emojis: Yes, Image Path: [path from request]); log `DRAFT | [filename] | SUCCESS`
- [X] T024 [US2] Create `.claude/facebook_watcher.py` — **Draft mode only** (publish mode added in T033): extend `BaseWatcher` from `watchers/base_watcher.py`; monitor glob `Needs_Action/facebook_*.md`; on new file detection: invoke `facebook_poster` skill Mode 1 (read file, call agent with skill prompt, create Plans/ draft); skip files already in `Needs_Action/processed/`; use `DedupeTracker` from `utils/dedupe_state.py`; log `DRAFT | [filename] | DETECTED`
- [X] T025 [P] [US2] Create `.claude/instagram_watcher.py` — **Draft mode only**: same `BaseWatcher` extension as T024 but monitoring `Needs_Action/instagram_*.md`; invoke `instagram_poster` skill Mode 1; use `DedupeTracker`
- [X] T026 [US2] In `.claude/facebook_watcher.py`: add validation that draft was created (check `Plans/facebook_[slug].md` exists after skill invocation); on skill failure → log `DRAFT | [filename] | FAIL`; move original file to `Needs_Action/processed/[filename]` after successful draft creation
- [X] T027 [P] [US2] In `.claude/instagram_watcher.py`: add same draft validation and processed-move logic as T026

**Checkpoint (US2)**: Drop `Needs_Action/facebook_*.md` → draft in `Plans/` within 60s. Drop `Needs_Action/instagram_*.md` without image → error file created. Both watchers confirmed working independently.

---

## Phase 6: User Story 3 — Publish Approved Post (Priority: P2) [P with Phase 5 setup, sequential for publish tools]

**Goal**: `[APPROVED]_facebook_*.md` in `Pending_Approval/` triggers Facebook post publication within 60 seconds. Same for Instagram with image validation. Retry logic and `[RETRY_FAILED]_` escalation work correctly.

**Independent Test**: Place `Pending_Approval/[APPROVED]_facebook_test.md` (with post content and Platform: facebook metadata) → verify post published, file moved to `Done/[POSTED]_facebook_test.md`, URL logged in `Logs/actions.log`. Then place file without `[APPROVED]_` prefix → verify SECURITY log entry and no publish attempt.

### Implementation for User Story 3 — Facebook

- [X] T028 [US3] In `.claude/facebook_mcp.py`: implement `@mcp.tool() async def facebook_create_post(text: str, image_path: str = "")` — pre-flight validation: `len(text) > 0`, `len(text) <= 63206`, if `image_path` then `os.path.exists(image_path)`; on validation fail return `{"status": "validation_error", ...}`; implement post creation flow: navigate to `facebook.com`, click `[aria-label*="What"]` composer, type text with `random.uniform(0.05, 0.15)` per-character delay, if image_path then click photo button and `set_input_files('input[type=file]', image_path)`, click `[aria-label="Post"]` button, wait for URL change confirming post, capture `post_url`; return status dict with `post_url`; log `FACEBOOK | facebook_create_post | SUCCESS | url:[post_url]`
- [X] T029 [US3] In `.claude/facebook_mcp.py`: add failure handling to `facebook_create_post` — on exception: log `FACEBOOK | facebook_create_post | FAIL | error:[msg]`; return `{"status": "fail", "message": str(exc)}`; session-expired detection: if page redirects to login → return `{"status": "session_expired"}`
- [X] T030 [US3] Add **Mode 2 (Publish)** section to `.claude/skills/facebook_poster.md`: validate `[APPROVED]_` prefix (STOP + SECURITY log if missing); extract post text from "Post Content" section; call `facebook_create_post` MCP tool; on success: add "Post Confirmation" block with `Posted At`, `Post URL`, `Status: POSTED`; rename `[APPROVED]_` → `[POSTED]_`; move to `Done/`; on failure: retry once after 60s; if retry fails → rename to `[RETRY_FAILED]_` in `Pending_Approval/` and alert user; follow exact structure of `linkedin_poster.md` Mode 2
- [X] T031 [US3] In `.claude/facebook_watcher.py`: add **publish mode** — add second monitored glob `Pending_Approval/[APPROVED]_facebook_*.md`; on detection: invoke `facebook_poster` skill Mode 2; use `DedupeTracker` to avoid double-processing; log detection event

### Implementation for User Story 3 — Instagram

- [X] T032 [P] [US3] In `.claude/instagram_mcp.py`: implement `@mcp.tool() async def instagram_create_post(image_path: str, caption: str)` — pre-flight: `image_path` non-empty, `os.path.exists(image_path)`, `len(caption) <= 2200`; on missing image: call `_write_error_file(image_path, caption)` to create `Needs_Action/errors/ERROR_instagram_missing_image_[ts].md`; return `{"status": "validation_error"}`; implement post flow: navigate to `instagram.com`, click `[aria-label="New post"]`, wait for modal, `set_input_files('input[type=file]', image_path)`, click "Next" twice, locate caption textarea (`textarea[aria-label*="caption"]` or `[contenteditable]`), type caption with randomised delay, click "Share", wait for `"Your post has been shared"` toast; capture post URL; return status dict; log `INSTAGRAM | instagram_create_post | SUCCESS | url:[post_url]`
- [X] T033 [P] [US3] In `.claude/instagram_mcp.py`: add failure handling to `instagram_create_post` — same pattern as T029; implement `_write_error_file()` helper that writes standardised error markdown to `Needs_Action/errors/`
- [X] T034 [P] [US3] Add **Mode 2 (Publish)** section to `.claude/skills/instagram_poster.md`: validate `[APPROVED]_` prefix; extract caption and image_path from "Post Content" and "Metadata" sections; call `instagram_create_post` MCP tool; handle success (move to `Done/[POSTED]_*`), retry, and failure (`[RETRY_FAILED]_`) exactly as per `facebook_poster.md` Mode 2; special case: if `validation_error` due to missing image → move to `Needs_Action/errors/` with image-missing note
- [X] T035 [P] [US3] In `.claude/instagram_watcher.py`: add **publish mode** — add second monitored glob `Pending_Approval/[APPROVED]_instagram_*.md`; invoke `instagram_poster` skill Mode 2 on detection; use `DedupeTracker`

**Checkpoint (US3)**: Full publish workflow working for both platforms. Security gate blocks unapproved files. Retry logic tested. `[POSTED]_` files in `Done/`, `[RETRY_FAILED]_` in `Pending_Approval/`.

---

## Phase 7: User Story 4 — Cross-Platform Content Planning (Priority: P3)

**Goal**: Single topic input → three coordinated drafts (LinkedIn, Facebook, Instagram) created within 90 seconds, each adapted to platform style and limits.

**Independent Test**: Invoke `social_content_planner` skill with topic "AI automation in 2026" → verify three files appear in `Plans/`: `linkedin_*.md` (≤3,000 chars, 3–5 hashtags, professional), `facebook_*.md` (≤63,206 chars, 2–3 hashtags, casual), `instagram_*.md` (≤2,200 chars, 5–10 hashtags, emojis, with `Image Path: [IMAGE REQUIRED]` placeholder).

- [X] T036 [US4] Create `.claude/skills/social_content_planner.md`: define input format (topic, key points, target audience optional); implement three-pass content generation — (1) LinkedIn draft: invoke `linkedin_poster.md` Mode 1 logic for professional tone ≤3,000 chars, 3–5 hashtags, no emojis; (2) Facebook draft: invoke `facebook_poster.md` Mode 1 logic for casual tone ≤63,206 chars, 2–3 hashtags; (3) Instagram draft: invoke `instagram_poster.md` Mode 1 logic for visual/emoji tone ≤2,200 chars, 5–10 hashtags — set `Image Path: [IMAGE REQUIRED — assign before submitting for approval]`; save all three to `Plans/` with platform-appropriate filenames (`linkedin_[slug].md`, `facebook_[slug].md`, `instagram_[slug].md`); log `SOCIAL_PLANNER | [topic-slug] | SUCCESS | drafts:3`; after creation: inform user "3 drafts created in Plans/ — assign image path to instagram draft before approving"
- [X] T037 [US4] In `social_content_planner.md`: add cross-platform consistency check — ensure all three drafts share the same core message/angle; explicitly adapt tone: LinkedIn = third-person professional insight, Facebook = first-person conversational story, Instagram = hook-first visual narrative with emojis
- [X] T038 [US4] In `social_content_planner.md`: add error handling — if topic is unclear (< 5 words, no key points), create error file `Needs_Action/errors/ERROR_social_planner_[slug].md` with clarification questions (topic, audience, goal); log `SOCIAL_PLANNER | [slug] | FAIL | error:unclear_topic`
- [X] T039 [P] [US4] Update `social_content_planner.md` instructions to confirm that the Instagram draft explicitly marks `Image Path: [IMAGE REQUIRED]` so the approval flow doesn't attempt publication without an image assignment

**Checkpoint (US4)**: Single topic → 3 coordinated drafts in Plans/ within 90 seconds. Instagram draft clearly flags image requirement.

---

## Phase 8: User Story 5 — Session Expiry Handling (Priority: P3)

**Goal**: Session expiry is surfaced in the dashboard within one polling cycle (≤60s) rather than causing a silent failure. `check_status` tools return accurate `dashboard_status` for Dashboard integration.

**Independent Test**: Delete `Secure/facebook_session/session_state.json` → call `facebook_check_status` → verify `session_valid: false`, `dashboard_status: "login_pending"`; verify Dashboard shows "login pending" in Social Media Status section.

- [X] T040 [US5] In `.claude/facebook_mcp.py`: ensure `facebook_check_status()` computes `dashboard_status` accurately — `"active"` when `session_valid: true` AND `browser_active: true`; `"login_pending"` when `session_valid: false` OR session file missing; `"error"` when browser launch previously failed; verify the tool returns correct status when called with no browser running (disk-only path must not throw)
- [X] T041 [P] [US5] In `.claude/instagram_mcp.py`: same `dashboard_status` logic as T040 for `instagram_check_status()`
- [X] T042 [US5] Update `Dashboard.md` — add **Social Media Status** section between "MCP Health" and "Service Status":
  ```
  ## Social Media Status
  | Platform | Session | Last Post | Watcher |
  |----------|---------|-----------|---------|
  | LinkedIn | ✅ LIVE | 2026-02-24 | ✅ Active |
  | Facebook | ⏳ Login Pending | — | ⏳ Pending setup |
  | Instagram | ⏳ Login Pending | — | ⏳ Pending setup |
  ```
  Note: Session status is updated by calling `facebook_check_status` and `instagram_check_status` MCP tools
- [X] T043 [US5] Update `Dashboard.md` — add two rows to the **MCP Health** table:
  ```
  | facebook | ⏳ LOGIN_PENDING | Playwright session not configured | Run setup_facebook.ps1 |
  | instagram | ⏳ LOGIN_PENDING | Playwright session not configured | Run setup_instagram.ps1 |
  ```
  and update Gold Tier Progress table: change Phase 2 status from "⏳ Next" to "🚧 In Progress"

**Checkpoint (US5)**: `facebook_check_status` and `instagram_check_status` return accurate session state at all times. Dashboard reflects current session state.

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: Wire everything together — register both MCP servers, run end-to-end smoke test, final dashboard update.

- [X] T044 Update `.mcp.json` — add `"facebook"` server block: `command: "python"`, `args: [".claude/facebook_mcp.py"]`, env vars matching WhatsApp block but with `SESSION_PATH: "Secure/facebook_session/"` (see `contracts/mcp-tools.md` for full config)
- [X] T045 [P] Update `.mcp.json` — add `"instagram"` server block: same structure as T044 but `args: [".claude/instagram_mcp.py"]` and `SESSION_PATH: "Secure/instagram_session/"`
- [X] T046 Update `Dashboard.md` — **Today's Summary** section: add Gold Phase 2 progress entry; update "Current Tier" line to `**GOLD** (Phase 2: Facebook + Instagram In Progress)`; add to "Recent Activity": `2026-02-26: 🚧 Gold Phase 2 (Facebook + Instagram) started - 2 MCP servers, 2 watchers, 3 skills`
- [X] T047 [P] Update `Dashboard.md` — **Tier Status Overview** table: add **Gold Phase 2** row with component list (Facebook MCP, Instagram MCP, Facebook Watcher, Instagram Watcher, facebook_poster, instagram_poster, social_content_planner); update **Complete Metrics** table to include Gold Phase 2 column
- [X] T048 End-to-end smoke test (manual) — follow `specs/004-fb-ig-playwright/quickstart.md` steps: (1) run `setup_facebook.ps1` and confirm session saved, (2) run `setup_instagram.ps1` and confirm session saved, (3) call `facebook_check_status` and `instagram_check_status` — both must return `session_valid: true`, (4) drop `Needs_Action/facebook_smoke_test.md` → verify draft in Plans/ within 60s, (5) place `[APPROVED]_facebook_smoke_test.md` in Pending_Approval/ → verify `[POSTED]_` in Done/ within 60s — document result in `Logs/actions.log` as `SMOKE_TEST | facebook | PASS`
- [X] T049 [P] End-to-end smoke test (Instagram) — same as T048 steps for Instagram: drop request with valid image path → draft in Plans/; approve and publish → `[POSTED]_` in Done/; confirm image appears in post — document in `Logs/actions.log` as `SMOKE_TEST | instagram | PASS`

**Checkpoint (Final)**: Both MCP servers registered in `.mcp.json`. Smoke tests PASS. Dashboard reflects Gold Phase 2 in progress. All 5 user stories independently verified.

---

## Dependencies & Execution Order

### Phase Dependencies

```
Phase 1 (Setup)
    │
    ▼
Phase 2 (Foundational) ─────── BLOCKS ──────────────────────┐
    │                                                         │
    ├── Phase 3 (US1-Facebook) ──┐                           │
    │   T010→T011→T012→T013      │ Both can run in           │
    ├── Phase 4 (US1-Instagram)  │ parallel after Phase 2    │
    │   T016→T017→T018→T019      │                           │
    │                            │                           │
    ├── Phase 5 (US2-Draft) ─────┤ Depends on US1 login     │
    │   T022→T026, T023→T027     │ tools existing (T013/T019)│
    │                            │                           │
    ├── Phase 6 (US3-Publish) ───┤ Depends on US1 servers   │
    │   T028→T031, T032→T035     │ and US2 skills (T022/T023)│
    │                            │                           │
    ├── Phase 7 (US4-Planner) ───┘ Depends on US2 skills     │
    │   T036→T039                                            │
    │                                                         │
    ├── Phase 8 (US5-Session)     Depends on check_status    │
    │   T040→T043                 tools (T014/T020)          │
    │                                                         │
    └── Phase 9 (Polish) ←────────────────────────────────── ┘
        T044→T049                Depends on all stories complete
```

### User Story Dependencies

| Story | Depends On | Can Parallelise With |
|-------|-----------|---------------------|
| US1 Facebook (Phase 3) | Phase 2 complete | US1 Instagram (Phase 4) |
| US1 Instagram (Phase 4) | Phase 2 complete | US1 Facebook (Phase 3) |
| US2 Draft (Phase 5) | US1 login tools (T013, T019) | US3 Publish (Phase 6) can begin after T028 |
| US3 Publish (Phase 6) | US1 servers + US2 skills | US4 Planner (Phase 7) |
| US4 Planner (Phase 7) | US2 skills (T022, T023) | US5 Session (Phase 8) |
| US5 Session (Phase 8) | check_status tools (T014, T020) | US4 Planner (Phase 7) |

### Within Each Phase

- Facebook and Instagram tasks marked [P] can run in parallel (different files)
- All `[P]` marked tasks within a phase can start simultaneously
- Non-`[P]` tasks follow sequential ordering within their phase

---

## Parallel Execution Examples

### Phase 3 + Phase 4 (after Phase 2 complete)

```
Worker A: T010 → T011 → T012 → T013 → T014 → T015  (Facebook server)
Worker B: T016 → T017 → T018 → T019 → T020 → T021  (Instagram server)
```

### Phase 5 (after T013 and T019 complete)

```
Worker A: T022 → T026  (Facebook poster skill + watcher draft mode)
Worker B: T023 → T027  (Instagram poster skill + watcher draft mode)
```

### Phase 6 (after Phase 5 complete)

```
Worker A: T028 → T029 → T030 → T031  (Facebook publish)
Worker B: T032 → T033 → T034 → T035  (Instagram publish)
```

### Phase 9 Final Polish

```
Worker A: T044 → T046 → T048  (Facebook config + dashboard + smoke test)
Worker B: T045 → T047 → T049  (Instagram config + dashboard + smoke test)
```

---

## Implementation Strategy

### MVP First (User Story 1 Only — 12 tasks)

1. Complete Phase 1: Setup (T001–T004)
2. Complete Phase 2: Foundational (T005–T009)
3. Complete Phase 3: US1-Facebook (T010–T015)
4. Complete Phase 4: US1-Instagram (T016–T021)
5. **STOP AND VALIDATE**: Both setup scripts work, sessions persist, check_status returns `session_valid: true`

### Incremental Delivery

1. **After Phase 1+2+3+4** (T001–T021): Login MVP — both platforms login, sessions persist
2. **After Phase 5+6** (T022–T035): Full post workflow — draft, approve, publish working
3. **After Phase 7** (T036–T039): Cross-platform planner — 3 drafts from one topic
4. **After Phase 8** (T040–T043): Resilience — session expiry surfaces gracefully
5. **After Phase 9** (T044–T049): Wired up — .mcp.json registered, dashboard complete, smoke tests PASS

### Suggested MVP Scope

**Phase 1 + 2 + 3** = 15 tasks = Working Facebook login with persistent session.
This delivers a fully demoable increment: Facebook MCP server running, one-time login via setup script, session persists across restarts, `facebook_check_status` returns live status.

---

## Notes

- `[P]` tasks operate on different files — no write conflicts
- Each `[US#]` label maps to the user story in `specs/004-fb-ig-playwright/spec.md`
- Phases 3 and 4 can run fully in parallel — both produce independent files
- Phases 5 and 6 can run in parallel per platform
- Phases 7 and 8 can run in parallel after their prerequisites
- Commit after each phase checkpoint for clean rollback points
- All `facebook_mcp.py` and `instagram_mcp.py` changes MUST keep all logging on stderr (never stdout) — MCP JSON-RPC uses stdout exclusively
- Session files MUST be in `Secure/` (outside vault indexing per Constitution Security Requirements)
- Every external post action MUST pass through `[APPROVED]_` gate — non-negotiable per Constitution Principle I
