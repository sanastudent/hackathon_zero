# Research: Facebook & Instagram Playwright Integration

**Phase 0 output** — resolves all technical unknowns before implementation

---

## Decision 1: Session Validation Strategy per Platform

**Decision**: Use the same 100-byte minimum + domain-specific cookie filter from WhatsApp
**Rationale**: The `session_state.json` produced by `launch_persistent_context().storage_state()` always contains cookies keyed by domain. Filtering for platform-specific domains is the most reliable validity check without making live network calls.
**Alternatives considered**:
- Checking login state by navigating to the platform and evaluating DOM selectors → slower (network latency), defeats the purpose of pre-launch validation
- Storing a `logged_in=true` flag in a sidecar file → fragile (flag can survive session expiry)

**Implementation**:
```python
# Facebook: cookies with "facebook.com" or ".facebook.com" in domain
has_fb = any("facebook" in c.get("domain","") for c in cookies)
# Instagram: cookies with "instagram.com" in domain
has_ig = any("instagram" in c.get("domain","") for c in cookies)
```

---

## Decision 2: Facebook Login Detection Selectors

**Decision**: Use two independent detection methods in parallel (same pattern as WhatsApp's 4-method QR detection):
1. Presence of `[aria-label="Facebook"]` nav header (top bar)
2. Presence of `[data-testid="royal_blue_bar"]` (main header, legacy)
3. Presence of `div[aria-label="Create"]` or `[role="navigation"]` (main nav)
4. URL change: page.url contains `facebook.com` and NOT `login` path

**Rationale**: Facebook's DOM is frequently updated; any single selector can be removed in a UI refresh. Using 4 methods in parallel means at least one survives any single UI change. This mirrors the WhatsApp 4-method QR detection.
**Alternatives considered**:
- Hardcoding a single CSS selector → breaks on any Facebook DOM update
- Using the login form's absence as detection → less reliable (form can be hidden without logout)

---

## Decision 3: Facebook Post Creation Selectors

**Decision**: Navigate to `https://www.facebook.com` (home feed), then use the "What's on your mind?" composer:

```
1. Click [aria-label*="What"] or [data-testid="status-attachment-mentions-input"]
2. Type text
3. Click [aria-label="Post"] button inside the modal/composer
4. Wait for URL change or success toast
```

Fallback: Navigate to `https://www.facebook.com/?composer=true` if available.

**Rationale**: Facebook's home feed composer is the most stable entry point for text posts. The `aria-label` attributes are more stable than data-testid which changes per build.
**Image support**: Upload via `input[type=file]` within the composer modal (the image attachment button opens a file picker; use `set_input_files()`).

---

## Decision 4: Instagram Login Detection Selectors

**Decision**: Multi-method detection:
1. Presence of `[aria-label="Home"] svg` (home icon in nav)
2. Presence of `nav [role="link"]` elements (logged-in navigation)
3. URL does NOT contain `/accounts/login/`
4. Presence of the Stories bar `section[aria-label*="Stories"]`

**Rationale**: Same multi-method resilience principle. Instagram uses aria-label heavily in their nav, making those selectors moderately stable.

---

## Decision 5: Instagram Post Creation Flow

**Decision**: Use the `+` (New Post) button in the bottom/side nav:

```
1. Click [aria-label="New post"] or svg with "+" path
2. In the create modal, click "Post" option (not Reel/Story)
3. Upload image: input[type=file].set_input_files(image_path)
4. Wait for image preview to load
5. Click "Next" → "Next" → caption field appears
6. Type caption
7. Click "Share"
8. Wait for "Your post has been shared." toast or URL change
```

**Rationale**: This is the standard Instagram post creation flow. The file upload step uses Playwright's `set_input_files()` which doesn't require a visible file dialog — it directly sets the file on the hidden `input[type=file]` element.
**Alternatives considered**:
- Instagram Business API → requires API approval, business account, app submission. Not viable for "normal accounts work" requirement.
- Mobile view automation → more complex viewport handling, different selectors

---

## Decision 6: Separate vs Unified MCP Server

**Decision**: Two separate MCP servers (`facebook_mcp.py` and `instagram_mcp.py`)
**Rationale**: Constitution Principle II requires "failure of one MUST NOT affect others". Separate servers mean a Facebook session expiry or browser crash does not block Instagram publishing, and vice versa. Each platform has its own session directory, browser instance, and reconnect logic. The WhatsApp pattern already established this precedent.
**Alternatives considered**:
- Single `social_mcp.py` with `platform` parameter → any server-level crash takes both platforms offline; complicates session management; harder to restart individually
- Shared browser instance → session cookies would bleed between platforms (Facebook and Instagram are Meta-linked but have separate cookie scopes)

---

## Decision 7: Watcher Design (Facebook & Instagram)

**Decision**: Two simple file-system watchers (`facebook_watcher.py`, `instagram_watcher.py`) following the `BaseWatcher` class pattern from `whatsapp_watcher.py`. Each monitors:
- `Needs_Action/<platform>_*.md` → invoke corresponding skill (draft mode)
- `Pending_Approval/[APPROVED]_<platform>_*.md` → call MCP publish tool

**Rationale**: This mirrors the existing watcher pattern precisely, keeping the architecture consistent. The watcher calls the MCP tool directly (same as WhatsApp watcher calling `send_message`).

---

## Decision 8: Draft File Structure per Platform

**Decision**: Each platform has its own draft template extending the LinkedIn poster pattern:

**Facebook draft** (`Plans/facebook_[topic].md`):
```markdown
# Facebook Post Draft
## Post Content
[post text — under 63,206 chars]
## Metadata
- Platform: facebook
- Character Count: X/63206
- Hashtags: 2-3 (casual)
- Tone: Conversational
- Image Path: [path or none]
```

**Instagram draft** (`Plans/instagram_[topic].md`):
```markdown
# Instagram Post Draft
## Post Content
[caption — under 2,200 chars]
## Metadata
- Platform: instagram
- Character Count: X/2200
- Hashtags: 5-10
- Emojis: Yes
- Image Path: [REQUIRED — path to image file]
```

**Rationale**: Platform-specific metadata helps the approval reviewer immediately see limits and requirements without opening a style guide.

---

## Decision 9: Session Directory Structure

**Decision**:
```
Secure/
├── whatsapp_session/    (existing)
│   └── session_state.json
├── facebook_session/    (new)
│   └── session_state.json
└── instagram_session/   (new)
    └── session_state.json
```
The Chromium persistent context writes many files to this directory (Default/, Cookies, etc.). Each platform gets a fully isolated Chromium profile — this prevents session bleed and allows independent lock clearing.

---

## Decision 10: Anti-Automation Detection Mitigations

**Decision**: Apply the same `--disable-blink-features=AutomationControlled` flag already used in WhatsApp. Additionally, add a randomised typing delay (50–150ms per character) for post text to avoid bot detection patterns.

**Rationale**: Facebook and Instagram have more aggressive bot detection than WhatsApp Web. The `AutomationControlled` flag suppresses the `navigator.webdriver` property. Randomised typing mimics human input speed.
**Alternatives considered**:
- User-Agent spoofing → Playwright already sets a realistic UA by default
- Proxy rotation → out of scope (single user account, not mass automation)

---

---

## Confirmed Shared Utilities (Phase 2 Foundational — from whatsapp_fastmcp.py)

These function signatures were verified by reading `.claude/whatsapp_fastmcp.py` and are used verbatim in `facebook_mcp.py` and `instagram_mcp.py`:

| Utility | Location | Notes |
|---------|----------|-------|
| `log_action(action, target, status, external_id="")` | lines 135–146 | Appends to `Logs/actions.log`, format: `YYYY-MM-DD HH:MM:SS \| ACTION \| TARGET \| STATUS` |
| `_check_playwright() -> bool` | lines 178–190 | Lazy check, caches result in `_playwright_available` |
| `_has_existing_session() -> bool` | lines 193–221 | 100-byte minimum, JSON parse, domain-cookie filter |
| `_kill_conflicting_processes(session_dir)` | lines 224–286 | wmic-based, only kills processes using our session dir |
| `_clear_stale_locks(session_dir) -> list` | lines 289–327 | Clears lockfile, SingletonLock, SingletonCookie, SingletonSocket |
| `_save_session() -> dict` | lines 850–956 | 3-attempt atomic write via tmp file + os.replace |
| `_save_and_verify_session(wait, max_attempts, min_cookies, label) -> dict` | lines 1002–1122 | 5-attempt save+verify loop |
| `_verify_session() -> dict` | lines 959–999 | Disk-only check, no browser required |
| `_on_context_closed()` | lines 1504–1524 | Synchronous BrowserContext.on("close") handler |
| `_auto_reconnect()` | lines 1527–1583 | Exponential backoff: 2s,4s,8s,16s,32s cap |
| `_periodic_session_save()` | lines 1436–1488 | Background task, skips if browser inactive |
| `_start_periodic_save()` / `_start_connection_monitor()` / `_start_keepalive()` | lines 1490–2073 | Task launchers |
| `_auto_init_browser_task()` | lines 2079–2151 | 3-attempt auto-launch on `AUTO_INIT_BROWSER=true` |
| `_server_lifespan(server)` | lines 2221–2360 | asynccontextmanager, triggers auto-init and graceful shutdown |
| `launch_args_full` / `launch_args_minimal` | lines 442–468 | Full anti-throttling flags + minimal fallback |
| `FastMCP("name", lifespan=_server_lifespan)` | line 2363 | With TypeError fallback for older mcp versions |

**Key substitutions for Facebook/Instagram**:
- `log_action("WHATSAPP", ...)` → `log_action("FACEBOOK", ...)` / `log_action("INSTAGRAM", ...)`
- Cookie domain filter: `"whatsapp"` → `"facebook"` / `"instagram"`
- `_start_keyword_polling()` is **not included** (no keyword monitoring needed for posting)
- `_wait_for_qr_scan_and_save()` is **replaced** by `_wait_for_login_and_save()` using platform selectors
- Navigate to: `https://web.whatsapp.com` → `https://www.facebook.com` / `https://www.instagram.com`

---

## Resolved: All NEEDS CLARIFICATION Items

| Unknown | Resolution |
|---------|-----------|
| Facebook DOM selectors for login detection | 4-method: nav header + royal_blue_bar + navigation role + URL check |
| Facebook post creation flow | Home feed composer → What's on your mind → type → Post button |
| Instagram DOM selectors for login detection | 4-method: Home svg + nav links + URL check + Stories bar |
| Instagram post creation flow | New Post button → file upload → Next → Next → caption → Share |
| Session validity per platform | Domain-specific cookie filter (facebook.com / instagram.com) |
| Separate vs unified server | Separate servers (Constitution Principle II compliance) |
| Anti-automation detection | AutomationControlled flag + randomised typing delay |
