# Research: Twitter/X Integration (005-twitter-integration)

**Phase**: 0 — Outline & Research
**Date**: 2026-03-04
**Branch**: 005-twitter-integration

---

## Decision 1: Python Client Library

**Decision**: Use Tweepy (v4.x) as the Twitter API client.

**Rationale**: Tweepy is the canonical Python library for the Twitter API. It handles OAuth 1.0a auth, API v2 endpoints, media upload via v1.1, automatic rate-limit headers, and clean exception hierarchy. The Gmail MCP uses `google-api-python-client` in the same role. Tweepy is the direct equivalent for Twitter.

**Alternatives considered**:
- `requests` with raw API calls — more verbose, more error-prone, no auto-auth management. Rejected.
- `httpx` async — unnecessary complexity for a polling-based MCP server. Rejected.

**Install**: `pip install tweepy python-dotenv`

---

## Decision 2: Authentication — OAuth 1.0a User Context

**Decision**: Use OAuth 1.0a with four credentials (API key, API secret, access token, access secret) stored in `.env`.

**Rationale**: OAuth 1.0a user context is the correct method for posting tweets on behalf of a specific user. OAuth 2.0 Bearer token (app-only) is read-only and cannot post. The user has already specified the correct four variables: `TWITTER_API_KEY`, `TWITTER_API_SECRET`, `TWITTER_ACCESS_TOKEN`, `TWITTER_ACCESS_SECRET`.

**Tweepy initialisation pattern**:
```python
client = tweepy.Client(
    consumer_key=TWITTER_API_KEY,
    consumer_secret=TWITTER_API_SECRET,
    access_token=TWITTER_ACCESS_TOKEN,
    access_token_secret=TWITTER_ACCESS_SECRET,
)
```

For media upload (requires v1.1 API), a separate `tweepy.API` object is needed:
```python
auth = tweepy.OAuth1UserHandler(
    TWITTER_API_KEY, TWITTER_API_SECRET,
    TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_SECRET
)
v1_api = tweepy.API(auth)
media = v1_api.media_upload(filename=media_path)
tweet = client.create_tweet(text=text, media_ids=[media.media_id])
```

**No session files required** — unlike WhatsApp/Facebook/Instagram, Twitter uses API token auth. No Playwright, no browser, no `Secure/` session directory.

---

## Decision 3: Media Upload Strategy

**Decision**: Use the v1.1 `media/upload` endpoint via `tweepy.API.media_upload()`, then attach the `media_id` to the v2 tweet via `client.create_tweet(media_ids=[...])`.

**Rationale**: Twitter API v2 does not have a native media upload endpoint; media upload still uses v1.1. Tweepy abstracts this cleanly. Image must exist on disk before upload — validate path before calling MCP.

**Supported formats**: JPEG, PNG, GIF, WEBP. Maximum size: 5 MB (images).

---

## Decision 4: Rate Limit Handling

**Decision**: Catch `tweepy.errors.TooManyRequests` (HTTP 429), log the event, and defer to the next polling cycle. Do NOT retry in a tight loop.

**Rate limits (verified)**:
| Tier     | Tweet posts   | Timeline reads        | Search (recent) | Mentions      |
|----------|---------------|-----------------------|-----------------|---------------|
| Free     | 50/month      | 300 req/15 min        | 10 req/15 min   | Limited       |
| Basic    | 50,000/month  | 300 req/15 min        | 300 req/15 min  | 15 req/15 min |

**Impact on design**: The spec assumption is confirmed — mention polling may not be available on Free tier. The `twitter_check_status()` tool will report whether mention polling is available based on the API tier response.

---

## Decision 5: Error Taxonomy

**Decision**: Map Tweepy exceptions to internal error codes used in `_log_action()`.

| Tweepy Exception              | HTTP | Internal Code          | Behaviour                              |
|-------------------------------|------|------------------------|----------------------------------------|
| `tweepy.Unauthorized`         | 401  | `AUTH_INVALID`         | Log, halt all operations, dashboard alert |
| `tweepy.Forbidden`            | 403  | `AUTH_FORBIDDEN`       | Log, escalate to human                |
| `tweepy.TooManyRequests`      | 429  | `RATE_LIMITED`         | Log, defer to next cycle (no retry)   |
| `tweepy.BadRequest`           | 400  | `VALIDATION_ERROR`     | Log, rename file `[VALIDATION_ERROR]_` |
| `tweepy.NotFound`             | 404  | `NOT_FOUND`            | Log, escalate                         |
| `tweepy.TwitterServerError`   | 5xx  | `API_ERROR`            | Log, retry once after 60s             |
| `tweepy.HTTPException`        | any  | `CONNECTION_ERROR`     | Log, retry once after 60s             |

---

## Decision 6: User Identity Resolution

**Decision**: Call `client.get_me(user_fields=["id", "username"])` at startup to resolve the authenticated account's ID and handle. Cache the result in-process; refresh on auth error.

**Tweet URL format**: `https://twitter.com/{username}/status/{tweet_id}`

---

## Decision 7: Mention Monitoring (Optional)

**Decision**: Implement mention polling as opt-in, disabled by default if the API returns a tier-restriction error. Controlled by `TWITTER_MENTION_POLLING=true/false` env var.

**API call**: `client.get_users_mentions(id=user_id, max_results=count, since_id=last_mention_id)`
The `since_id` parameter enables incremental polling (only new mentions).

**State persistence**: Last seen mention ID stored in `.claude/.twitter_watcher_state.json` (same pattern as dedupe files used by Facebook/WhatsApp watchers).

---

## Architecture Alignment with Existing Stack

| Component          | Twitter Pattern                    | Existing Pattern Reference           |
|--------------------|------------------------------------|--------------------------------------|
| MCP server         | `twitter_mcp.py` via FastMCP       | `gmail_fastmcp.py` (API-based auth)  |
| Watcher            | `twitter_watcher.py` poll loop     | `facebook_watcher.py`                |
| Dedupe state       | `.twitter_watcher_state.json`      | `.facebook_watcher_dedupe.json`      |
| Skills             | `twitter_poster.md`, `twitter_summarizer.md` | `facebook_poster.md`       |
| MCP registration   | Entry in `.mcp.json`               | Existing gmail, facebook entries     |
| Auth storage       | Four env vars in `.env`            | `GMAIL_*` env vars in `.env`         |
| Session storage    | None (API-based, no session files) | N/A                                  |
| Log format         | `YYYY-MM-DD HH:MM:SS \| TWEET \| filename \| STATUS` | `actions.log` standard |

**Key difference from Facebook/Instagram**: No Playwright, no browser launch, no session management, no `Secure/` directory. Twitter integration is purely API-based — significantly simpler to set up and more reliable (no browser dependency).

---

---

## Decision 8: Orchestrator File Monitoring Strategy

**Decision**: Use `watchdog` (v4.x) `Observer` + `FileSystemEventHandler` for event-driven filesystem monitoring, with a thread-safe `queue.Queue` as the work buffer.

**Rationale**: Event-driven monitoring with `watchdog` gives instant file detection (no polling delay) and near-zero idle CPU — the OS notifies the process when a file is created. Polling with `time.sleep()` (as used in `twitter_watcher.py`) would work but introduces up to N-seconds latency and wastes CPU. For an orchestrator that must remain idle between tasks, `watchdog` is the correct choice.

**Alternatives considered**:
- Polling loop (like `twitter_watcher.py`) — simple but adds 30s+ latency and wastes CPU. Rejected for orchestrator.
- `inotify` (Linux only) — not cross-platform; user is on Windows 10. Rejected.
- `watchdog` with `PollingObserver` — fallback if `WindowsApiObserver` fails; acceptable.

**Install**: `pip install watchdog`

---

## Decision 9: Claude Subprocess Invocation Pattern

**Decision**: Invoke Claude Code CLI as a subprocess using `subprocess.run(["claude", "-p", prompt], ...)` with the prompt explicitly naming the skill file and the target path.

**Rationale**: The orchestrator must drive Claude the same way a human user would — via the Claude Code CLI. Using `-p` (non-interactive prompt) allows the orchestrator to pass the content request path and skill name as a single string. `capture_output=True` lets the loop capture stdout for re-injection in subsequent iterations.

**Alternatives considered**:
- Direct Python import/call of skill logic — skills are markdown files, not Python modules. Rejected.
- MCP tool call for orchestration — MCP tools cover Twitter API; orchestration (file routing + skill invocation) is a separate concern. Rejected.

---

## Decision 10: Ralph Wiggum Loop Re-injection Strategy

**Decision**: On each failed verification, re-invoke Claude with the previous attempt's stdout appended to the prompt as context: `"Previous attempt output: {stdout}\n\nPlease retry..."`.

**Rationale**: A blind retry (same prompt every time) is likely to fail the same way. Passing prior output gives Claude visibility into what went wrong and allows it to adjust. This is the minimum viable context-enrichment strategy without requiring a separate analysis step.

**Max iterations**: 5. Based on: most transient failures resolve within 1–2 retries; 5 attempts ≈ 10 minutes max wait before human escalation; avoids infinite loops.

---

## Open Questions Resolved

| Question | Resolution |
|----------|-----------|
| Which OAuth flow? | OAuth 1.0a user context (four-credential) for posting |
| Tweepy version? | Latest Tweepy 4.x (supports API v2) |
| Media upload? | v1.1 `media/upload` via `tweepy.API`, then attach media_id to v2 tweet |
| Character limit? | 280 characters (standard; X Premium 25k is out of scope per spec) |
| Mention monitoring tier? | Free tier may not support it; implement as opt-in with graceful disable |
| Session files needed? | No — API tokens do not expire like browser sessions |
| Retry strategy? | Once after 60s for 5xx/connection errors; no retry for 429 (defer to next cycle) |
| Orchestrator monitoring? | `watchdog` event-driven (Decision 8) — instant detection, zero idle CPU |
| Orchestrator Claude invocation? | `subprocess.run(["claude", "-p", prompt])` CLI (Decision 9) |
| Ralph Wiggum Loop re-injection? | Append previous stdout to prompt for context-enriched retries (Decision 10) |
