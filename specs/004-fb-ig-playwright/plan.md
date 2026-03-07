# Implementation Plan: Facebook & Instagram Playwright Integration (Gold Tier Phase 2)

**Branch**: `004-fb-ig-playwright` | **Date**: 2026-02-26 | **Spec**: `specs/004-fb-ig-playwright/spec.md`
**Input**: Feature specification from `/specs/004-fb-ig-playwright/spec.md`

---

## Summary

Add persistent Playwright browser automation for Facebook and Instagram, following the exact same pattern as the existing WhatsApp MCP server (`whatsapp_fastmcp.py`). Two separate MCP servers (`facebook_mcp.py`, `instagram_mcp.py`), two setup scripts, two file-system watchers, two publishing skills, and a cross-platform content planner skill. All session management, reconnect logic, and background task infrastructure is copied verbatim from the WhatsApp server with platform-specific substitutions.

**Key constraints**:
- No API keys — uses standard browser login + Playwright persistent context
- Instagram posts MUST include an image; text-only posts are out of scope
- Both platforms use the same `[APPROVED]_` → `[POSTED]_` file-prefix approval workflow
- Sessions persist to `Secure/<platform>_session/` — never committed to git

---

## Technical Context

**Language/Version**: Python 3.10+ (same as WhatsApp MCP server)
**Primary Dependencies**:
- `mcp[cli]` with `FastMCP` — MCP server framework
- `playwright` (async API) — browser automation
- `asyncio` — async background tasks (session save, keepalive, reconnect)
- `pathlib`, `json`, `os`, `subprocess` — standard library only (no extra deps)

**Storage**: File-based — session cookies in `Secure/<platform>_session/session_state.json`; audit log in `Logs/actions.log`
**Testing**: Manual smoke tests (T048–T049) — Playwright browser sessions cannot be unit-tested in isolation
**Target Platform**: Windows 10 (PowerShell 5.1 setup scripts); Python cross-platform
**Project Type**: Standalone MCP servers + polling watchers
**Performance Goals**:
- Draft detection within 60s of file drop (watcher poll interval: 30s)
- Post publication within 60s of `[APPROVED]_` detection
- Session save within 120s of login; verified within 30s of server restart

**Constraints**:
- `--disable-blink-features=AutomationControlled` required to suppress `navigator.webdriver`
- Per-character random typing delay (50–150ms) for bot-detection mitigation
- MCP server stdout is reserved for JSON-RPC — all logging goes to stderr only
- Two processes MUST NOT share the same Chromium user data directory simultaneously

---

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Status |
|-----------|-------|--------|
| **I. Human-in-the-Loop** | All posts require explicit `[APPROVED]_` file prefix. Security gate rejects and logs any unapproved publish attempt. Watcher detects the prefix but does NOT auto-publish without it. | ✅ PASS |
| **II. MCP-First Architecture** | Two separate MCP servers (`facebook_mcp.py`, `instagram_mcp.py`) — all Playwright browser actions are inside MCP tools. No direct API calls. Failure of one does NOT affect the other (separate server processes, separate session dirs, separate browser instances). | ✅ PASS |
| **III. Progressive Autonomy** | Gold Phase 2 activates only after Gold Phase 1 (Odoo) is stable. Silver Tier capabilities (Gmail, WhatsApp, LinkedIn) are unaffected. Dry-run path: `facebook_check_status` / `instagram_check_status` tools work without any browser session. | ✅ PASS |
| **IV. Audit Everything** | All MCP tool calls, draft detections, publish attempts, retries, and security events logged to `Logs/actions.log` in `YYYY-MM-DD HH:MM:SS \| ACTION \| TARGET \| STATUS` format. Log never contains credentials, session cookies, or PII. | ✅ PASS |
| **V. Fail Safely** | Failed publish → retry once after 60s → if still fails → `[RETRY_FAILED]_` prefix in `Pending_Approval/` + user alert. Browser launch failure after 4 attempts → dashboard status `error`, server stays online. Missing image → error file in `Needs_Action/errors/` before any browser action. | ✅ PASS |

**Constitution Check Result**: ✅ **PASS** — no gates violated; no complexity justification required.

---

## Project Structure

### Documentation (this feature)

```text
specs/004-fb-ig-playwright/
├── plan.md              ← This file
├── research.md          ← Phase 0: 10 decisions, all NEEDS CLARIFICATION resolved
├── data-model.md        ← Phase 1: 5 entities + state machine
├── quickstart.md        ← Phase 1: Setup + daily usage + troubleshooting
├── contracts/
│   └── mcp-tools.md     ← Phase 1: 6 MCP tool contracts + error taxonomy
├── checklists/
│   └── requirements.md  ← 12/12 items PASS
└── tasks.md             ← Phase 2: 49 tasks, T001–T047 complete
```

### Source Code

```text
.claude/
├── facebook_mcp.py          ← NEW (T010–T014, T028–T029, T040): Facebook FastMCP server
│                                 Tools: facebook_login, facebook_create_post, facebook_check_status
├── instagram_mcp.py         ← NEW (T016–T020, T032–T033, T041): Instagram FastMCP server
│                                 Tools: instagram_login, instagram_create_post, instagram_check_status
├── facebook_watcher.py      ← NEW (T024–T027, T031): Polling watcher (draft + publish modes)
├── instagram_watcher.py     ← NEW (T025–T027, T035): Polling watcher (draft + publish + image validation)
├── setup_facebook.ps1       ← NEW (T015): 5-step one-command login setup
├── setup_instagram.ps1      ← NEW (T021): 5-step one-command login setup
└── skills/
    ├── facebook_poster.md   ← NEW (T022, T030): Mode 1 (Draft) + Mode 2 (Publish)
    ├── instagram_poster.md  ← NEW (T023, T034): Mode 1 (image required) + Mode 2 (Publish)
    └── social_content_planner.md  ← NEW (T036–T039): Cross-platform 3-draft coordinator

Secure/
├── facebook_session/        ← NEW (T001): Chromium profile dir (gitignored)
│   └── session_state.json   ←   Written by Playwright storage_state()
└── instagram_session/       ← NEW (T002): Chromium profile dir (gitignored)
    └── session_state.json

Logs/
├── actions.log              ← EXISTING (append-only audit trail)
├── facebook_debug.log       ← NEW (T004): Facebook browser diagnostics
└── instagram_debug.log      ← NEW (T004): Instagram browser diagnostics

.mcp.json                    ← UPDATED (T044–T045): Added facebook + instagram server blocks
Dashboard.md                 ← UPDATED (T042–T043, T046–T047): Social Media Status + MCP Health
.gitignore                   ← UPDATED: Secure/facebook_session/, Secure/instagram_session/
```

---

## Phase 0: Research Decisions

All unknowns resolved in `research.md`. Summary of key decisions:

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Session validation | 100-byte min + domain cookie filter | Same as WhatsApp; no live network needed |
| FB login detection | 4-method: aria-label + royal_blue_bar + nav role + URL | Resilience against DOM changes |
| FB post flow | Home feed composer → `[aria-label*="What"]` → type → Post button | Most stable FB entry point |
| IG login detection | 4-method: home SVG + nav links + URL check + Stories bar | Same multi-method resilience |
| IG post flow | New post (+) → file upload → Next×2 → caption → Share | Standard Instagram creation flow |
| Server architecture | **Two separate** MCP servers | Constitution Principle II: failure isolation |
| Watcher design | Standalone polling scripts (not BaseWatcher subclass) | BaseWatcher designed for inbound API watchers; file-reaction pattern fits finance_watcher.py better |
| Anti-bot | `--disable-blink-features=AutomationControlled` + random typing delay 50–150ms | Suppresses `navigator.webdriver`; mimics human typing |

---

## Phase 1: Data Model Summary

Full details in `data-model.md`. Five entities:

| Entity | Location | Key Rules |
|--------|----------|-----------|
| `ContentRequest` | `Needs_Action/<platform>_*.md` | Instagram MUST have `Image Path:` field |
| `PostDraft` | `Plans/<platform>_*.md` | FB ≤63,206 chars; IG ≤2,200 chars + image |
| `ApprovedPost` | `Pending_Approval/[APPROVED]_*.md` | Prefix is the security gate |
| `SessionState` | `Secure/<platform>_session/session_state.json` | >100 bytes; platform cookie present |
| `ActionLogEntry` | `Logs/actions.log` | Append-only; no credentials |

### Post Lifecycle State Machine

```
Needs_Action/<platform>_*.md
    ↓ [watcher draft mode]
Plans/<platform>_*.md
    ↓ [human: submit for approval]
Pending_Approval/[APPROVED]_<platform>_*.md
    ↓ [watcher publish mode → MCP tool]
    ├── SUCCESS → Done/[POSTED]_*.md
    ├── RETRY_FAIL → Pending_Approval/[RETRY_FAILED]_*.md
    └── UNAPPROVED → Security log (no file move)
```

---

## Phase 1: MCP Tool Contracts

Full specs in `contracts/mcp-tools.md`. Six tools across two servers:

### Facebook MCP (`facebook_mcp.py`)

| Tool | Inputs | Key Output Fields |
|------|--------|-------------------|
| `facebook_login()` | none | `status`, `session_saved`, `cookies_count`, `session_file` |
| `facebook_create_post(text, image_path="")` | text (req, ≤63,206), image_path (opt) | `status`, `post_url`, `character_count` |
| `facebook_check_status()` | none | `session_valid`, `browser_active`, `dashboard_status` |

### Instagram MCP (`instagram_mcp.py`)

| Tool | Inputs | Key Output Fields |
|------|--------|-------------------|
| `instagram_login()` | none | `status`, `session_saved`, `cookies_count`, `session_file` |
| `instagram_create_post(image_path, caption)` | image_path (req), caption (req, ≤2,200) | `status`, `post_url`, `hashtag_count` |
| `instagram_check_status()` | none | `session_valid`, `browser_active`, `dashboard_status` |

---

## Implementation Order (Task Phases)

Phases and dependencies fully detailed in `tasks.md`.

### Phase 1: Setup (T001–T004) ✅
Session directories, log placeholders, dependency verification.

### Phase 2: Foundational (T005–T009) ✅
Confirm WhatsApp utility signatures for copy-paste accuracy.

### Phase 3: US1 — Facebook Login (T010–T015) ✅
`facebook_mcp.py` + `setup_facebook.ps1`. 4-method login detection, session persistence.

### Phase 4: US1 — Instagram Login (T016–T021) ✅ [parallel with Phase 3]
`instagram_mcp.py` + `setup_instagram.ps1`. Same pattern, Instagram selectors.

### Phase 5: US2 — Draft Mode (T022–T027) ✅
`facebook_poster.md` (Mode 1) + `instagram_poster.md` (Mode 1) + both watchers (draft detection).

### Phase 6: US3 — Publish Mode (T028–T035) ✅
`facebook_create_post` + `instagram_create_post` tools + Mode 2 sections in skills + watchers publish detection.

### Phase 7: US4 — Cross-Platform Planner (T036–T039) ✅
`social_content_planner.md` — single topic → 3 coordinated drafts.

### Phase 8: US5 — Session Expiry (T040–T043) ✅
`dashboard_status` accuracy, Dashboard Social Media Status section.

### Phase 9: Polish (T044–T049)
`.mcp.json` registration (T044–T045 ✅), Dashboard final (T046–T047 ✅), smoke tests (T048–T049 — manual, pending live sessions).

---

## Shared Utility Pattern

Both MCP servers reuse the following utilities verbatim from `whatsapp_fastmcp.py` (verified in Phase 2):

```python
# Session management
log_action(action, target, status, external_id="")
_check_playwright() -> bool
_has_existing_session() -> bool          # platform cookie filter substituted
_clear_stale_locks(session_dir)
_kill_conflicting_processes(session_dir)
_save_session() -> dict
_save_and_verify_session(wait, max_attempts, min_cookies, label) -> dict
_verify_session() -> dict                # disk-only, no browser needed

# Browser lifecycle
_on_context_closed()
_auto_reconnect()                        # exp backoff: 2s→4s→8s→16s→32s cap
_periodic_session_save()                 # 120s background save
_start_periodic_save() / _start_connection_monitor() / _start_keepalive()
_auto_init_browser_task()               # AUTO_INIT_BROWSER=true trigger
_server_lifespan(server)               # asynccontextmanager

# Browser launch (4-attempt fallback)
launch_args_full / launch_args_minimal  # Chromium → chrome → msedge
```

**Key substitutions** (the ONLY things that differ between platforms):
- `SESSION_PATH` env var → `Secure/<platform>_session/`
- Logger name → `facebook_mcp` / `instagram_mcp`
- `DEBUG_LOG` → `Logs/<platform>_debug.log`
- Cookie domain filter: `"facebook"` / `"instagram"` (replaces `"whatsapp"`)
- `log_action("WHATSAPP", ...)` → `log_action("FACEBOOK", ...)` / `"INSTAGRAM"`
- Navigation URL: `https://www.facebook.com` / `https://www.instagram.com`
- Login detection: platform-specific selectors (see research.md Decisions 2 and 4)
- `_wait_for_qr_scan_and_save()` → `_wait_for_login_and_save()` using email/password selectors
- `_start_keyword_polling()` → **omitted** (posting-only; no incoming message monitoring)

---

## Risk Register

| Risk | Severity | Mitigation |
|------|----------|-----------|
| Facebook/Instagram DOM changes break selectors | Medium | 4-method login detection; any single selector can fail silently |
| Session expiry (30–90 day cookies) | Low | `_verify_session()` + `dashboard_status: login_pending` surface expiry clearly |
| Dual-browser profile conflict | Low | Separate session directories per platform; watcher does NOT open its own browser |
| Instagram image not found on disk | Low | Pre-flight validation before any browser action; error file created immediately |
| Anti-bot detection by Meta | Medium | `AutomationControlled` flag + random typing delay; acceptable risk for single-account personal use |
| MCP server crash | Low | Claude Desktop auto-restarts each server independently; sessions persist to disk |

---

## Open Items (Post-Implementation)

| Item | Status |
|------|--------|
| T048: Facebook smoke test | ⏳ Pending — requires live Facebook session |
| T049: Instagram smoke test | ⏳ Pending — requires live Instagram session + image file |
| Session renewal automation | Out of scope — user runs setup script to re-login |
| Twitter/X integration | Phase 3 — not part of this specification |

---

**Implementation Status**: 🚧 IN PROGRESS — Code complete (T001–T047). Pending smoke tests (T048–T049) which require live browser sessions.
