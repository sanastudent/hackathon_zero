# Feature Specification: Facebook & Instagram Playwright Integration (Gold Tier Phase 2)

**Feature Branch**: `004-fb-ig-playwright`
**Created**: 2026-02-26
**Status**: Draft
**Input**: User description: "Implement Facebook and Instagram integration for Gold Tier Phase 2 using Playwright (exactly like WhatsApp automation)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - One-Time Social Login Setup (Priority: P1)

A business owner runs a setup script that opens a browser, logs into Facebook or Instagram once, and permanently saves the session. All future posts are published automatically without re-logging in.

**Why this priority**: Without a saved session there is nothing else to automate. This is the foundation for every other story.

**Independent Test**: Run the setup script, complete the login in the browser window, then verify a session file appears in `Secure/facebook_session/` or `Secure/instagram_session/`. Restart the script and confirm the browser skips login entirely.

**Acceptance Scenarios**:

1. **Given** no saved session exists, **When** the user runs `setup_facebook.ps1`, **Then** a browser window opens to the Facebook login page and waits for manual login.
2. **Given** the user logs in manually, **When** login completes, **Then** session cookies are saved to `Secure/facebook_session/session_state.json` and the server reports "session saved".
3. **Given** a valid session is already saved, **When** the setup script runs again, **Then** the browser opens directly to the Facebook feed — no login prompt — and the server is ready within 30 seconds.
4. **Given** a saved session, **When** the Instagram setup script runs, **Then** the same pattern applies for `Secure/instagram_session/`.

---

### User Story 2 - Draft Content for Facebook or Instagram (Priority: P2)

A user drops a content request file into `Needs_Action/` and within 60 seconds receives a platform-optimised draft in `Plans/` ready for review.

**Why this priority**: Content creation is the primary daily workflow — it feeds the approval and publishing loop.

**Independent Test**: Create a `Needs_Action/facebook_ai_post.md` file with a topic, then verify a draft appears in `Plans/facebook_ai_post.md` within 60 seconds that respects the 63,206-character limit and includes 2–3 hashtags.

**Acceptance Scenarios**:

1. **Given** a `Needs_Action/facebook_*.md` content request exists, **When** the watcher detects it, **Then** a draft is created in `Plans/` within 60 seconds with casual tone and 2–3 hashtags.
2. **Given** a `Needs_Action/instagram_*.md` content request exists with an image path, **When** the watcher detects it, **Then** a draft is created with up to 2,200 characters, 5–10 hashtags, emojis, and the image path retained.
3. **Given** an Instagram request with no image path specified, **When** the watcher processes it, **Then** an error file is created in `Needs_Action/errors/` indicating image is required.
4. **Given** a Facebook draft is created, **When** the user reviews it, **Then** character count and hashtag count are visible in the draft metadata.

---

### User Story 3 - Publish Approved Post (Priority: P2)

An approved post in `Pending_Approval/[APPROVED]_*.md` is published to Facebook or Instagram within 60 seconds of approval, with the result logged and the file moved to `Done/`.

**Why this priority**: Publication is the end-to-end value delivery — without it the drafting workflow has no output.

**Independent Test**: Place an `[APPROVED]_facebook_*.md` file in `Pending_Approval/`, then verify within 60 seconds: the post appears on Facebook, the file is renamed `[POSTED]_` and moved to `Done/`, and the action is logged in `Logs/actions.log`.

**Acceptance Scenarios**:

1. **Given** an `[APPROVED]_facebook_*.md` in `Pending_Approval/`, **When** the watcher detects it, **Then** the post is published via the Facebook MCP server within 60 seconds.
2. **Given** a successful Facebook post, **When** the MCP returns a post URL, **Then** the file is moved to `Done/[POSTED]_*.md` and the URL is logged as `YYYY-MM-DD HH:MM:SS | POST | filename | SUCCESS | url:post_url`.
3. **Given** an `[APPROVED]_instagram_*.md` with a valid image path, **When** published, **Then** the image and caption are posted to Instagram and the result is logged.
4. **Given** a post publication fails, **When** the retry (after 60 seconds) also fails, **Then** the file is renamed `[RETRY_FAILED]_` and stays in `Pending_Approval/`, and the user is alerted.

---

### User Story 4 - Cross-Platform Content Planning (Priority: P3)

A user requests content on a single topic and receives three coordinated drafts — one for LinkedIn, one for Facebook, one for Instagram — each adapted to its platform's style and limits.

**Why this priority**: Cross-platform planning multiplies content value but depends on Stories 2 and 3 being stable first.

**Independent Test**: Invoke the `social_content_planner` skill with a topic, then verify three draft files appear in `Plans/` within 60 seconds: `linkedin_*.md`, `facebook_*.md`, `instagram_*.md`, each with appropriate character count and hashtag count.

**Acceptance Scenarios**:

1. **Given** a cross-platform content request, **When** the social content planner skill runs, **Then** three draft files are created: LinkedIn (≤3,000 chars, 3–5 hashtags), Facebook (≤63,206 chars, 2–3 hashtags), Instagram (≤2,200 chars, 5–10 hashtags + emojis).
2. **Given** the three drafts are created, **When** the user reviews them, **Then** each shares the same core message but uses platform-appropriate tone, length, and format.

---

### User Story 5 - Session Expiry Handling (Priority: P3)

When a saved Facebook or Instagram session expires, the system detects this gracefully and surfaces a "login pending" status in the dashboard instead of silently failing.

**Why this priority**: Sessions expire periodically; silent failures would block publishing without notice.

**Independent Test**: Delete or corrupt the session file, then trigger a post request and verify the dashboard shows "login pending" and the post is not attempted silently.

**Acceptance Scenarios**:

1. **Given** a session expires or is missing, **When** the MCP server attempts to use Playwright, **Then** it returns a "session expired — re-run setup script" status and updates the dashboard session indicator.
2. **Given** session expiry is detected, **When** the user runs the setup script again, **Then** the session is renewed and publishing resumes normally.

---

### Edge Cases

- What happens when a Facebook post exceeds 63,206 characters? → Validation must reject it before attempting to publish; error logged with character count.
- What happens when an Instagram image path does not exist on disk? → Error file created in `Needs_Action/errors/`; no publish attempt made.
- What happens when the browser fails to launch after four attempts? → Error logged; dashboard status shows "browser launch failed"; setup script required.
- What happens when a `[POSTED]_` destination file already exists in `Done/`? → Append a timestamp suffix to avoid overwrite; log the collision.
- What happens when Instagram's session is valid but Facebook's has expired? → Each platform's MCP server handles its own session independently; only the expired one shows "login pending".
- What happens when the watcher processes an `[APPROVED]_` file that lacks a platform prefix? → Move to `Needs_Action/errors/` with "unknown platform" error.

## Requirements *(mandatory)*

### Functional Requirements

#### Facebook MCP Server

- **FR-001**: System MUST provide a Facebook MCP server (`facebook_mcp.py`) using the same Playwright persistent-context pattern as the WhatsApp MCP server.
- **FR-002**: System MUST persist Facebook session cookies to `Secure/facebook_session/session_state.json` and reload them on every server startup.
- **FR-003**: Facebook MCP MUST expose `facebook_login()`, `facebook_create_post(text, image_path)`, and `facebook_check_status()` tools.
- **FR-004**: `facebook_create_post` MUST validate that post text does not exceed 63,206 characters before attempting to publish.
- **FR-005**: Session files under 100 bytes MUST be treated as missing/corrupt and trigger the login flow.

#### Instagram MCP Server

- **FR-006**: System MUST provide an Instagram MCP server (`instagram_mcp.py`) using the same Playwright persistent-context pattern.
- **FR-007**: System MUST persist Instagram session cookies to `Secure/instagram_session/session_state.json`.
- **FR-008**: Instagram MCP MUST expose `instagram_login()`, `instagram_create_post(image_path, caption)`, and `instagram_check_status()` tools.
- **FR-009**: `instagram_create_post` MUST validate: caption ≤ 2,200 characters AND image path exists on disk before publishing.
- **FR-010**: If image file is missing, the system MUST write an error file to `Needs_Action/errors/` and abort the publish.

#### Setup Scripts

- **FR-011**: `setup_facebook.ps1` MUST follow the same 5-step pattern as `setup_whatsapp.ps1`: check Python, check dependencies, check existing session, prepare directories, start server with browser.
- **FR-012**: `setup_instagram.ps1` MUST follow the same pattern as `setup_facebook.ps1`.
- **FR-013**: Setup scripts MUST display clear instructions for first-time login and suppress the login prompt when a valid session exists.

#### Watchers

- **FR-014**: `facebook_watcher.py` MUST monitor `Needs_Action/facebook_*.md` and `Pending_Approval/[APPROVED]_facebook_*.md` files.
- **FR-015**: `instagram_watcher.py` MUST monitor `Needs_Action/instagram_*.md` and `Pending_Approval/[APPROVED]_instagram_*.md` files.
- **FR-016**: Watchers MUST detect new files within 60 seconds and trigger the appropriate MCP tool call.

#### Agent Skills

- **FR-017**: `facebook_poster.md` skill MUST support Mode 1 (draft) and Mode 2 (publish) matching the LinkedIn poster skill structure.
- **FR-018**: `instagram_poster.md` skill MUST support Mode 1 (draft with image requirement) and Mode 2 (publish).
- **FR-019**: `social_content_planner.md` skill MUST generate three coordinated drafts (LinkedIn, Facebook, Instagram) from a single topic input.

#### Approval Workflow

- **FR-020**: All posts MUST follow the `Pending_Approval/` → `Approved/` → `Done/` workflow with file prefix conventions: `[APPROVED]_`, `[POSTED]_`, `[RETRY_FAILED]_`.
- **FR-021**: Posts MUST NOT be published unless the file prefix is `[APPROVED]_`; attempts without approval MUST be rejected and logged as a security event.
- **FR-022**: On publication failure, the system MUST retry once after 60 seconds before escalating to `[RETRY_FAILED]_`.

#### Logging

- **FR-023**: All actions MUST be logged to `Logs/actions.log` in the format: `YYYY-MM-DD HH:MM:SS | ACTION | filename | STATUS | url:post_url`.

#### Dashboard

- **FR-024**: Dashboard MCP Health section MUST include `facebook` and `instagram` server status entries.
- **FR-025**: Dashboard MUST show a Social Media Status section with session state (active/login pending) and last post time for each platform.
- **FR-026**: Dashboard MUST update Gold Tier Progress to show Phase 2 (FB + IG) as in progress.

### Key Entities

- **Content Request**: A markdown file in `Needs_Action/` containing topic, key points, and optional image path. Triggers draft generation.
- **Post Draft**: A markdown file in `Plans/` containing the post text, metadata (platform, character count, hashtag count), and a review checklist.
- **Approved Post**: A markdown file in `Pending_Approval/` prefixed `[APPROVED]_` containing the final post text ready for publishing.
- **Session State**: A JSON file in `Secure/<platform>_session/session_state.json` containing browser cookies for persistent login.
- **Action Log Entry**: A line in `Logs/actions.log` recording every system action with timestamp, action type, filename, status, and optional URL.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: One-time setup completes in under 5 minutes per platform — from running the script to having a saved session ready for automated use.
- **SC-002**: Content request → draft appears in `Plans/` within 60 seconds of the file being dropped in `Needs_Action/`.
- **SC-003**: Approved post → published on the social platform within 60 seconds of the file appearing in `Pending_Approval/`.
- **SC-004**: Cross-platform planner creates 3 coordinated drafts (LinkedIn, Facebook, Instagram) from a single topic input within 90 seconds.
- **SC-005**: Session persists across server restarts — no re-login required for a minimum of 7 days under normal use.
- **SC-006**: 100% of posts require explicit `[APPROVED]_` prefix; unapproved publish attempts are rejected and logged.
- **SC-007**: All system actions are traceable in `Logs/actions.log` within 5 seconds of occurrence.
- **SC-008**: Session expiry is surfaced in the dashboard within one polling cycle (≤60 seconds) rather than causing a silent failure.

## Assumptions

- Facebook and Instagram accounts use standard personal/business login (email + password) — no OAuth API keys required.
- The Playwright browser automation approach mirrors `whatsapp_fastmcp.py` exactly: persistent context, session save/reload, four-attempt browser launch fallback, exponential backoff reconnect.
- Instagram posts require an image; text-only Instagram posts are out of scope for this feature.
- Twitter/X integration is explicitly Phase 3 and excluded from this specification.
- LinkedIn integration already exists and is working; `social_content_planner.md` will reuse the existing LinkedIn poster skill.
- The `Logs/` and `Pending_Approval/` directories already exist from Silver Tier; no directory creation work is needed beyond `Secure/facebook_session/` and `Secure/instagram_session/`.
- Dashboard updates are to `Dashboard.md` following the existing format established in prior tiers.
