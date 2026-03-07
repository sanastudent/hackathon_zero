# Feature Specification: Twitter/X Integration (Gold Tier Phase 3)

**Feature Branch**: `005-twitter-integration`
**Created**: 2026-03-04
**Status**: Draft
**Input**: User description: "Gold Tier Phase 3 — Twitter/X Integration with MCP server, approval workflow, watcher, agent skills, and dashboard integration."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Publish Approved Tweet (Priority: P1)

A business owner places a content file prefixed `[APPROVED]_twitter_*.md` into `Pending_Approval/`. Within 60 seconds the tweet (with optional image) is published to the Twitter/X account, the file is moved to `Done/[POSTED]_*.md`, and the event is logged.

**Why this priority**: Publishing is the end-to-end value delivery for the integration. All other stories depend on a working post pathway.

**Independent Test**: Place an `[APPROVED]_twitter_hello_world.md` file in `Pending_Approval/` containing 280 characters or fewer. Within 60 seconds verify: the tweet appears on the live Twitter/X timeline, the file is moved to `Done/[POSTED]_twitter_hello_world.md`, and `Logs/actions.log` contains a timestamped SUCCESS entry with the tweet URL.

**Acceptance Scenarios**:

1. **Given** an `[APPROVED]_twitter_*.md` file exists in `Pending_Approval/`, **When** the watcher detects it, **Then** the tweet content is posted to Twitter/X within 60 seconds.
2. **Given** a successful tweet publication, **When** the Twitter API returns a tweet ID/URL, **Then** the file is moved to `Done/[POSTED]_*.md` and the URL is logged as `YYYY-MM-DD HH:MM:SS | TWEET | filename | SUCCESS | url:tweet_url`.
3. **Given** a tweet with an optional image path specified, **When** published, **Then** the image is attached to the tweet and both text and media appear on the timeline.
4. **Given** a tweet publication fails, **When** a single automatic retry also fails, **Then** the file is renamed `[RETRY_FAILED]_` in `Pending_Approval/` and an alert entry is added to the log.
5. **Given** a file without the `[APPROVED]_` prefix is found in `Pending_Approval/`, **When** the watcher sees it, **Then** it is ignored and no publish attempt is made.

---

### User Story 2 - Draft Tweet from Content Request (Priority: P2)

A user drops a content request file (`Needs_Action/twitter_*.md`) describing a topic or raw content. Within 60 seconds a tweet draft appears in `Plans/` respecting Twitter's character limit and the platform's conversational tone.

**Why this priority**: Content drafting is the primary daily workflow — it feeds the approval and publishing loop without which the user would write all tweets manually.

**Independent Test**: Create `Needs_Action/twitter_product_launch.md` containing a topic description. Within 60 seconds verify: a file appears in `Plans/twitter_product_launch.md` with tweet text of 280 characters or fewer, a character count field, and a review checklist.

**Acceptance Scenarios**:

1. **Given** a `Needs_Action/twitter_*.md` request file exists, **When** the watcher detects it, **Then** a tweet draft is created in `Plans/` within 60 seconds containing tweet text ≤280 characters.
2. **Given** the content request includes a desired tone (professional/casual/promotional), **When** the draft is generated, **Then** the draft matches the requested tone.
3. **Given** the content request includes an image path, **When** the draft is generated, **Then** the image path is preserved in the draft metadata for the publisher to attach.
4. **Given** a draft is created, **When** the user reviews it in `Plans/`, **Then** character count, hashtag count, and a `→ Move to Pending_Approval/ to schedule` instruction are visible.
5. **Given** an image path is specified but the file does not exist on disk, **When** the draft is generated, **Then** a warning is added to the draft metadata; the draft is still created for review.

---

### User Story 3 - View Twitter Status in Dashboard (Priority: P2)

The `Dashboard.md` file shows the Twitter/X account connection status, the most recently published tweet (text preview + timestamp), and the count of tweets pending approval — all updated within one polling cycle.

**Why this priority**: Visibility into the automation's state allows the business owner to spot issues (broken credentials, backlog of pending tweets) without checking Twitter directly.

**Independent Test**: After publishing a tweet, open `Dashboard.md` and verify: account status shows "connected", last tweet shows the correct preview and timestamp, and pending count matches the number of `[APPROVED]_twitter_*` files in `Pending_Approval/`.

**Acceptance Scenarios**:

1. **Given** valid Twitter/X credentials are configured, **When** the dashboard is viewed, **Then** account status shows "connected" and the handle/account name.
2. **Given** a tweet was recently published, **When** the dashboard is viewed, **Then** the last tweet section shows: tweet text preview (first 80 chars), timestamp, and tweet URL.
3. **Given** tweets are awaiting approval, **When** the dashboard is viewed, **Then** the pending tweets count equals the number of `[APPROVED]_twitter_*` files in `Pending_Approval/`.
4. **Given** Twitter credentials are invalid or missing, **When** the dashboard is viewed, **Then** account status shows "credentials error — check .env" rather than silently showing zero.

---

### User Story 4 - Summarize Long-Form Content as a Tweet (Priority: P3)

A user runs the `twitter_summarizer` skill with a block of long-form content (e.g. a blog post, article summary, or report excerpt). The skill produces a punchy, on-brand tweet draft of 280 characters or fewer that captures the key message.

**Why this priority**: Repurposing existing long-form content into tweets amplifies content reach, but the skill depends on the draft pathway (Story 2) being stable first.

**Independent Test**: Invoke the `twitter_summarizer` skill with a 500-word article excerpt. Verify the output is ≤280 characters, includes a clear call to action or key takeaway, and the draft is placed in `Plans/`.

**Acceptance Scenarios**:

1. **Given** long-form content input, **When** the summarizer skill runs, **Then** the output tweet is ≤280 characters and captures the primary message.
2. **Given** the output is created, **When** reviewed, **Then** a character count and a `→ Move to Pending_Approval/ to publish` instruction are included.
3. **Given** the content is in a language other than English, **When** the summarizer runs, **Then** the output is in the same language as the source content.

---

### User Story 5 - Monitor Twitter Mentions (Priority: P3)

The system periodically queries the Twitter/X API for incoming mentions of the account and surfaces any new mentions as notification files in `Needs_Action/` for the user to review.

**Why this priority**: Monitoring mentions closes the social engagement loop, but it is a secondary capability dependent on the core posting workflow being solid.

**Independent Test**: Trigger a mention of the account from an external account. Within the configured polling interval (default 15 minutes), verify a `Needs_Action/twitter_mention_*.md` file is created containing the mentioning user, tweet text, and timestamp.

**Acceptance Scenarios**:

1. **Given** a new mention arrives on the Twitter/X account, **When** the next polling cycle completes, **Then** a `Needs_Action/twitter_mention_*.md` file is created with the mention text, sender handle, and timestamp.
2. **Given** no new mentions exist since the last poll, **When** the cycle completes, **Then** no file is created and no log entry is written.
3. **Given** the mention polling credentials are insufficient (API tier restriction), **When** polling is attempted, **Then** a single warning is logged and polling is gracefully disabled rather than retrying in a loop.

---

---

### User Story 6 - Automatic Orchestration of Content Requests (Priority: P1)

A business owner drops a `twitter_*.md` content request file into `Needs_Action/`. Within 60 seconds the orchestration service detects the file and automatically invokes the content drafting workflow — no manual command required. The full file-to-draft lifecycle completes without human intervention.

**Why this priority**: Without an automated trigger, the user must manually run the skill for every content request. The orchestrator closes the hands-free automation loop that makes the Gold Tier valuable.

**Independent Test**: Place `Needs_Action/twitter_auto_test.md` and take no further action. Within 60 seconds verify: a draft appears in `Plans/twitter_auto_test.md` and `Logs/orchestrator.log` contains a timestamped entry for the file with the processing outcome.

**Acceptance Scenarios**:

1. **Given** a `twitter_*.md` file is placed in `Needs_Action/`, **When** the orchestrator detects it, **Then** the content drafting workflow is launched automatically within 60 seconds.
2. **Given** the drafting workflow completes, **When** the draft file appears in `Plans/`, **Then** the orchestrator logs the outcome (filename, timestamp, SUCCESS) to `Logs/orchestrator.log`.
3. **Given** multiple content request files arrive at the same time, **When** the orchestrator detects them, **Then** each file is processed; no file is silently skipped.
4. **Given** no `twitter_*.md` files are in `Needs_Action/`, **When** the orchestrator is running, **Then** it idles without consuming significant CPU or memory resources.

---

### User Story 7 - Completion Verification Loop (Ralph Wiggum Loop) (Priority: P1)

After launching the content drafting workflow, the orchestrator verifies the result was actually delivered. If the expected output is not found, it re-attempts the workflow automatically. The loop retries up to 5 times; if all attempts fail, the request is escalated to `Needs_Action/errors/` for human review.

**Why this priority**: A single-shot automation with no verification leaves the user unaware of silent failures. The verification loop guarantees every content request either produces a draft or surfaces a clear error — no work is silently dropped.

**Independent Test**: Configure the orchestrator with a content request that will fail (e.g., empty file). Verify: the orchestrator attempts processing 5 times (each attempt logged with iteration number to `Logs/orchestrator.log`), then moves the file to `Needs_Action/errors/` with a "max retries exceeded" log entry.

**Acceptance Scenarios**:

1. **Given** the orchestrator completes a processing attempt, **When** it checks for the expected output, **Then** if the output exists (file in `Done/` or `Plans/`), the task is marked complete and processing stops.
2. **Given** the expected output is not found after an attempt, **When** the orchestrator evaluates the result, **Then** it re-injects the request for another attempt, passing the previous attempt's output as context.
3. **Given** 5 consecutive attempts all fail to produce verified output, **When** the loop reaches its maximum, **Then** the original request file is moved to `Needs_Action/errors/` and a "max retries exceeded" entry is written to `Logs/orchestrator.log`.
4. **Given** any processing attempt, **When** executed, **Then** the attempt number, timestamp, and outcome (verified / not verified) are logged to `Logs/orchestrator.log`.
5. **Given** an escalated file in `Needs_Action/errors/`, **When** the user fixes and returns it to `Needs_Action/`, **Then** the loop resets and attempts processing fresh (not counting prior attempts).

---

### User Story 8 - Background Process Management (Priority: P2)

The orchestration service starts once (manually or at system startup) and runs indefinitely in the background. It consumes no meaningful resources when idle. When a Twitter content request file arrives, it activates the workflow and — after completion — returns to idle, ready for the next file.

**Why this priority**: A service that must be manually restarted for each file is operationally fragile. Background management ensures continuous automation without user effort.

**Independent Test**: Start the orchestrator. Verify it shows as running with negligible CPU. Place a content request file, wait for processing to complete, then wait 30 seconds. Verify the orchestrator is still running and idle (not crashed, not consuming elevated CPU). Place a second content request file and verify it is processed automatically.

**Acceptance Scenarios**:

1. **Given** the orchestrator is started, **When** no files are in `Needs_Action/`, **Then** the process remains alive and idle with no significant CPU usage.
2. **Given** the orchestrator detects a new `twitter_*.md` file, **When** it activates the workflow, **Then** resources allocated for that workflow are released upon completion.
3. **Given** the workflow for one file completes, **When** the orchestrator returns to idle, **Then** it is immediately ready to detect and process the next file.
4. **Given** the orchestrator is stopped by the user, **When** restarted, **Then** it resumes monitoring from the current state of `Needs_Action/` without reprocessing already-completed files.

---

### Edge Cases

- What happens when the orchestrator crashes mid-loop? → On restart, it should detect any `twitter_*.md` files still in `Needs_Action/` and begin the loop fresh; it must not duplicate-process files already in `Done/` or `Plans/`.
- What happens when all 5 loop iterations fail with the same error? → The file is moved to `Needs_Action/errors/` with the last error context appended; no further retries are made without user intervention.
- What happens when two orchestrator instances are accidentally started simultaneously? → Only one instance should process any given file; duplicate processing must be prevented via a file-lock or equivalent guard.
- What happens when a tweet exceeds 280 characters? → The watcher must reject the publish attempt, log a validation error, and rename the file `[VALIDATION_ERROR]_` in `Pending_Approval/`.
- What happens when the attached image file does not exist at publish time? → The publish is aborted; the file is renamed `[IMAGE_MISSING]_` and an error is logged; no partial tweet is sent.
- What happens when Twitter API rate limits are hit? → The system must back off, log the rate-limit event, and retry on the next polling cycle rather than hammering the API.
- What happens when Twitter API credentials are revoked mid-session? → The watcher detects the auth error, updates the dashboard to "credentials error", and halts all publish attempts until credentials are refreshed.
- What happens when a `[POSTED]_` destination file already exists in `Done/`? → A timestamp suffix is appended to avoid overwrite; the collision is logged.
- What happens when a content request file has no readable text? → An error file is created in `Needs_Action/errors/` with a "empty content request" message; no draft is generated.
- What happens when the Twitter API is temporarily unavailable? → The publish attempt is retried once after 60 seconds; on second failure the file is marked `[RETRY_FAILED]_`.

## Requirements *(mandatory)*

### Functional Requirements

#### Twitter/X Connection & Credentials

- **FR-001**: System MUST connect to Twitter/X using API credentials stored securely in environment variables; credentials must never be hardcoded in any file.
- **FR-002**: System MUST verify credential validity at startup and report credential status (connected / credentials error) to the dashboard.
- **FR-003**: System MUST support posting tweets with text only (≤280 characters) and tweets with an attached image.
- **FR-004**: System MUST expose a credential health-check capability that returns account handle and connection state without posting.

#### Tweet Publishing

- **FR-005**: System MUST reject any tweet where the text exceeds 280 characters before attempting to publish; the file must be renamed `[VALIDATION_ERROR]_` and the error logged.
- **FR-006**: System MUST attach an image to a tweet only when the image file exists on disk at publish time; missing images must abort the publish.
- **FR-007**: System MUST log every publish attempt outcome (SUCCESS or FAILURE) to `Logs/actions.log` in the format: `YYYY-MM-DD HH:MM:SS | TWEET | filename | STATUS | url:tweet_url`.
- **FR-008**: On a publish failure, the system MUST retry exactly once after 60 seconds; if the retry fails, the file must be renamed `[RETRY_FAILED]_` and remain in `Pending_Approval/`.

#### Twitter Watcher

- **FR-009**: The watcher MUST monitor `Needs_Action/twitter_*.md` for incoming content requests and trigger draft generation within 60 seconds of file creation.
- **FR-010**: The watcher MUST monitor `Pending_Approval/[APPROVED]_twitter_*.md` for approved tweets and trigger publishing within 60 seconds of file detection.
- **FR-011**: The watcher MUST monitor `Pending_Approval/[APPROVED]_twitter_*.md` for approved tweets and trigger publishing within 60 seconds of file detection.
- **FR-012**: The watcher MUST ignore files without the `[APPROVED]_` prefix in `Pending_Approval/`; no publish attempt must be made for unapproved files.
- **FR-013**: The watcher MUST optionally poll for Twitter/X mentions at a configurable interval (default 15 minutes) and create `Needs_Action/twitter_mention_*.md` files for new mentions found.

#### Agent Skills

- **FR-014**: The `twitter_poster` skill MUST support Mode 1 (generate a tweet draft from a topic or content and save to `Plans/`) and Mode 2 (move an approved draft to `Pending_Approval/[APPROVED]_*` for publishing).
- **FR-015**: Mode 1 of `twitter_poster` MUST produce a draft with: tweet text ≤280 characters, character count, hashtag count, tone indicator, and a reviewer checklist.
- **FR-016**: The `twitter_summarizer` skill MUST accept long-form content and produce a tweet-length summary (≤280 characters) placed in `Plans/`.
- **FR-017**: Both skills MUST preserve image path metadata when an image is specified in the original request.

#### Approval Workflow

- **FR-018**: All tweets MUST follow the `Needs_Action/` → `Plans/` → `Pending_Approval/[APPROVED]_` → `Done/[POSTED]_` workflow; no direct publishing outside this flow is permitted.
- **FR-019**: Unapproved publish attempts (missing `[APPROVED]_` prefix) MUST be rejected and logged as a security event.
- **FR-020**: Successfully published tweets must be moved from `Pending_Approval/` to `Done/[POSTED]_*.md` atomically (rename, not copy-then-delete).

#### Orchestration Service

- **FR-024**: The system MUST include a background orchestration service that continuously monitors `Needs_Action/` for files matching the `twitter_*.md` pattern.
- **FR-025**: On detecting a new `twitter_*.md` file, the orchestrator MUST automatically trigger the content drafting workflow using the `twitter_poster` skill without requiring a manual user command.
- **FR-026**: The orchestrator MUST log every action (file detected, workflow started, attempt outcome, escalation) to `Logs/orchestrator.log` in the format: `YYYY-MM-DD HH:MM:SS | ORCHESTRATOR | filename | action | detail`.
- **FR-027**: The orchestrator MUST prevent duplicate processing — a file already present in `Done/` or `Plans/` MUST NOT be reprocessed.

#### Completion Verification Loop (Ralph Wiggum Loop)

- **FR-028**: After each processing attempt, the orchestrator MUST verify task completion by confirming that the expected output file exists in `Done/` or `Plans/`.
- **FR-029**: If completion is not verified, the orchestrator MUST re-attempt the workflow, passing the previous attempt's output as context for the next iteration.
- **FR-030**: The orchestrator MUST limit re-attempts to a maximum of 5 iterations per content request file.
- **FR-031**: Each iteration attempt MUST be logged to `Logs/orchestrator.log` with the attempt number (1–5), timestamp, and whether completion was verified.
- **FR-032**: After 5 failed iterations, the orchestrator MUST move the original content request file to `Needs_Action/errors/` with an appended error summary and log a "max retries exceeded" escalation entry.

#### Process Management

- **FR-033**: The orchestrator MUST operate as a long-running background process that remains alive between file-processing events without user interaction.
- **FR-034**: When no `twitter_*.md` files are present in `Needs_Action/`, the orchestrator MUST remain in a low-resource idle state consuming negligible CPU.
- **FR-035**: On completion of a content workflow, the orchestrator MUST release all resources allocated for that workflow and return to idle monitoring state.
- **FR-036**: The orchestrator MUST support manual start/stop and SHOULD support automatic start (e.g., on system startup or via a configuration flag).
- **FR-037**: On restart after a crash or stop, the orchestrator MUST detect unprocessed `twitter_*.md` files already in `Needs_Action/` and process them, without reprocessing files already in `Done/` or `Plans/`.

#### Dashboard Integration

- **FR-021**: `Dashboard.md` MUST include a Twitter/X Status section showing: account connection status, account handle (when connected), last tweet preview (first 80 characters) with timestamp and URL, and pending tweet count.
- **FR-022**: Dashboard Twitter/X status MUST update within one polling cycle (≤60 seconds) of a status change (new tweet published, credential error detected).
- **FR-023**: Dashboard Gold Tier Progress section MUST be updated to show Phase 3 (Twitter/X) as in progress.

### Key Entities

- **Content Request**: A markdown file in `Needs_Action/twitter_*.md` containing the desired topic, optional tone, optional image path, and any key points to include.
- **Tweet Draft**: A markdown file in `Plans/` containing tweet text (≤280 chars), character count, hashtag count, tone, optional image path, and a review checklist.
- **Approved Tweet**: A markdown file in `Pending_Approval/[APPROVED]_twitter_*.md` containing the final tweet text ready for publishing.
- **Published Tweet Record**: The `[POSTED]_twitter_*.md` file in `Done/` containing tweet text, publish timestamp, and the live tweet URL.
- **Mention Notification**: A markdown file in `Needs_Action/twitter_mention_*.md` containing the mentioning user handle, mention text, and timestamp.
- **Action Log Entry**: A line in `Logs/actions.log` recording every system action with timestamp, action type, filename, status, and optional tweet URL.
- **Orchestration Service**: The background process that monitors `Needs_Action/` for Twitter content request files and coordinates the full drafting-to-publication lifecycle automatically.
- **Orchestrator Log Entry**: A line in `Logs/orchestrator.log` recording every orchestrator action — file detection, workflow trigger, loop iteration, verification outcome, and escalation — with timestamp and detail.
- **Verification Loop State**: The transient state tracked per content request file recording how many iterations have been attempted, the last attempt's output context, and whether completion has been verified.
- **Escalated Request**: A content request file moved to `Needs_Action/errors/` after 5 failed verification iterations, containing the original request plus an appended error summary for human review.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Approved tweet is published to Twitter/X within 60 seconds of the `[APPROVED]_` file appearing in `Pending_Approval/`.
- **SC-002**: Tweet draft is generated in `Plans/` within 60 seconds of a content request file appearing in `Needs_Action/`.
- **SC-003**: 100% of tweets require explicit `[APPROVED]_` prefix before publishing; any attempt to publish without approval is rejected and logged.
- **SC-004**: Dashboard shows correct Twitter/X account status, last tweet preview, and pending count within 60 seconds of any state change.
- **SC-005**: Character limit enforcement is 100% reliable — no tweet exceeding 280 characters is ever submitted to the API.
- **SC-006**: All system actions (draft created, tweet published, error encountered) are recorded in `Logs/actions.log` within 5 seconds of occurrence.
- **SC-007**: The `twitter_summarizer` skill reduces any long-form content to a tweet-length output (≤280 characters) capturing the core message, in one pass.
- **SC-008**: API rate-limit errors result in graceful backoff — the system never hammers the Twitter API and the pending file is not lost or corrupted.
- **SC-009**: Credential errors are surfaced in the dashboard within one polling cycle (≤60 seconds) rather than causing silent failures.
- **SC-010**: Content request files placed in `Needs_Action/twitter_*.md` are automatically picked up and processed within 60 seconds — no manual trigger required.
- **SC-011**: Every orchestrator action (file detection, each loop iteration, escalation) is logged to `Logs/orchestrator.log` within 5 seconds of occurrence.
- **SC-012**: Failed or unverified processing attempts are automatically re-attempted up to 5 times; no request is silently dropped.
- **SC-013**: After 5 consecutive failed iterations, the content request is escalated to `Needs_Action/errors/` within 60 seconds of the final failure.
- **SC-014**: The orchestrator consumes negligible CPU while idle (no active `twitter_*.md` files in `Needs_Action/`).
- **SC-015**: No content request file is processed twice — once it reaches `Done/` or `Plans/`, the orchestrator does not re-trigger it.
- **SC-016**: After a restart, any unprocessed `twitter_*.md` files in `Needs_Action/` are automatically detected and queued within 60 seconds.

## Assumptions

- The user already holds a Twitter/X Developer account with a project and app configured; API credentials (API key, API secret, access token, access secret) are available before implementation begins.
- Standard tweet character limit of 280 characters applies; X Premium extended post limits (25,000 characters) are out of scope for this feature.
- Twitter API v2 Free tier does not support reading timelines or mentions for all accounts; mention monitoring (FR-013) may require Basic-tier API access. The system must gracefully disable mention polling if the API tier is insufficient rather than blocking core publishing functionality.
- Image attachments are single images per tweet; multi-image posts and video uploads are out of scope for Phase 3.
- The `Logs/`, `Pending_Approval/`, `Plans/`, `Done/`, and `Needs_Action/` directories already exist from prior tiers; no directory scaffolding is needed beyond verifying they exist.
- Dashboard updates are to `Dashboard.md` following the format established in Silver and Gold Tier Phase 2.
- The approval workflow (Needs_Action → Plans → Pending_Approval → Done) is unchanged from the pattern established for WhatsApp, LinkedIn, Facebook, and Instagram.
- Thread/reply posting and tweet scheduling are out of scope for Phase 3; single-tweet publishing only.
- The orchestration service runs on the same machine as the Obsidian vault and has direct file-system access to `Needs_Action/`, `Plans/`, `Done/`, and `Logs/`.
- The "Ralph Wiggum Loop" (completion verification loop) re-uses the same content request context enriched with prior attempt output; each iteration is not a blind retry but a context-aware re-attempt.
- Duplicate-processing prevention relies on checking whether a processed output file already exists in `Plans/` or `Done/` before each iteration; no external lock database is required for Phase 3.
- The orchestrator need not process multiple `twitter_*.md` files in strict parallel; sequential processing (one file at a time) is acceptable for Phase 3 volume.
- Automatic startup (e.g., at OS login or via task scheduler) is a supported but optional configuration; the orchestrator MUST always support manual start as the baseline.
