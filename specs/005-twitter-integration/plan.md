# Implementation Plan: Twitter/X Integration (Gold Tier Phase 3)

**Branch**: `005-twitter-integration` | **Date**: 2026-03-04 | **Last Updated**: 2026-03-05 | **Spec**: specs/005-twitter-integration/spec.md
**Input**: Feature specification from `/specs/005-twitter-integration/spec.md`

## Summary

Twitter/X Integration (Gold Tier Phase 3) adds tweet publishing, draft generation, mention monitoring, and dashboard visibility to the Personal AI Employee. Tweepy (v4.x) with OAuth 1.0a user context calls Twitter API v2 (tweet creation) and v1.1 (media upload). The MCP server mirrors `gmail_fastmcp.py` in structure. Unlike Facebook/Instagram (Playwright-based), Twitter uses persistent API tokens — no browser, no session management required.

**Phase 3 extension (2026-03-05)**: An orchestration layer (`orchestrator.py`) is added to auto-process Twitter content requests hands-free. It monitors `Needs_Action/` for `twitter_*.md` files, spawns a Claude subprocess to run the `twitter_poster` skill, and verifies completion via the Ralph Wiggum Loop (up to 5 context-enriched re-attempts). The orchestrator runs as a long-lived idle background process.

## Technical Context

**Language/Version**: Python 3.11+ (already installed in .venv)
**Primary Dependencies**: `tweepy` v4.x (new), `mcp[cli]` FastMCP (already installed from prior tiers), `watchdog` v4.x (new — filesystem event monitoring for orchestrator)
**Storage**: File-based markdown (Needs_Action/, Plans/, Pending_Approval/, Done/); `.claude/.twitter_watcher_state.json` for watcher deduplication and mention `since_id`; `Logs/orchestrator.log` for orchestrator audit trail
**Testing**: Manual smoke test per `specs/005-twitter-integration/quickstart.md` (no automated tests; spec does not request TDD)
**Target Platform**: Windows 10, Claude Code local, Python .venv
**Project Type**: Single — additive extension to existing Gold Tier multi-integration project
**Performance Goals**: ≤60 seconds from approved file detection to tweet publish; ≤60 seconds from content request to draft in Plans/; orchestrator idle CPU ≈ 0%
**Constraints**: 280-character tweet limit enforced pre-publish; Free tier: 50 tweets/month; mention polling may require Basic API tier; no Playwright dependency; max 5 orchestrator iterations per file before escalation

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design and after Phase 9 orchestrator addition.*

| Principle | Check | Result |
|-----------|-------|--------|
| I. Human-in-the-Loop | All tweets require explicit `[APPROVED]_` prefix; watcher rejects any file without it and logs a SECURITY event. Orchestrator processes content requests (drafting only) — no tweet is published without a human-placed `[APPROVED]_` prefix. | ✅ PASS |
| II. MCP-First | All Twitter API calls go through `twitter_mcp.py` (FastMCP); no direct API calls from skills, watcher, or orchestrator | ✅ PASS |
| III. Progressive Autonomy | Gold Phase 2 (Facebook + Instagram) confirmed stable; orchestrator is additive — does not modify existing watcher or MCP server | ✅ PASS |
| IV. Audit Everything | Every watcher event and API call logged to `Logs/actions.log`; every orchestrator action (detection, loop iteration, escalation) logged to `Logs/orchestrator.log` | ✅ PASS |
| V. Fail Safely | Auth errors halt operations and surface to Dashboard; 5xx errors retry once then escalate to `[RETRY_FAILED]_`; 429 defers to next cycle; tier restrictions disable polling gracefully; orchestrator max-retry escalates to `Needs_Action/errors/` | ✅ PASS |

**Constitution gate: ALL 5 PASS. No violations. No complexity tracking required.**

## Project Structure

### Documentation (this feature)

```text
specs/005-twitter-integration/
├── plan.md                        # This file
├── research.md                    # Phase 0 output (complete)
├── data-model.md                  # Phase 1 output (complete)
├── quickstart.md                  # Phase 1 output (complete)
├── contracts/
│   └── twitter-mcp-tools.md       # Phase 1 output (complete)
└── tasks.md                       # Phase 2 output (/sp.tasks)
```

### Source Code (repository root)

```text
.claude/
├── twitter_mcp.py                  # NEW — FastMCP server (Tweepy OAuth 1.0a, 5 tools)
├── twitter_watcher.py              # NEW — file system watcher (draft + publish + mentions)
├── orchestrator.py                 # NEW (Phase 9) — background service: monitors Needs_Action/, spawns Claude subprocess, Ralph Wiggum Loop
├── skills/
│   ├── twitter_poster.md           # NEW — Mode 1 (Draft) + Mode 2 (Publish)
│   └── twitter_summarizer.md       # NEW — long-form content → tweet summary
└── .twitter_watcher_state.json     # NEW — deduplication state + mention since_id

Needs_Action/
├── twitter_*.md                    # Content requests (detected by orchestrator → processed)
├── twitter_mention_*.md            # Mention notifications (created by watcher)
└── errors/                         # Escalated requests (max retries exceeded)

Plans/
└── twitter_*.md                    # Tweet drafts for human review

Pending_Approval/
└── [APPROVED]_twitter_*.md         # Approved tweets awaiting automated publish

Done/
└── [POSTED]_twitter_*.md           # Published tweet records with live URL

Logs/
├── actions.log                     # Audit trail (existing, append-only)
└── orchestrator.log                # NEW (Phase 9) — orchestrator action log

.mcp.json                           # ADD "twitter" MCP server entry
Dashboard.md                        # ADD Twitter/X Status section + Phase 3 progress
```

**Structure Decision**: File-based single-project extension. No new top-level directories. All new code goes in `.claude/`. Changes to `.mcp.json` and `Dashboard.md` are additive. Mirrors existing Gold Phase 2 pattern (2 Python files, 2 skill files, 1 state file, 2 file updates). Phase 9 adds one new Python file (`orchestrator.py`) and one new log file (`Logs/orchestrator.log`).

## Key Architecture Decisions

From `research.md`:

1. **Tweepy v4.x** — canonical Python Twitter client; handles OAuth, API v2/v1.1, rate-limit headers, clean exception hierarchy.
2. **Dual client objects** — `tweepy.Client` (API v2, tweet creation + mentions) + `tweepy.API` (v1.1, media upload). Media upload is two-step: v1.1 `media_upload` → `media_id` → attach to v2 `create_tweet`.
3. **OAuth 1.0a User Context** — four credentials in `.env`: `TWITTER_API_KEY`, `TWITTER_API_SECRET`, `TWITTER_ACCESS_TOKEN`, `TWITTER_ACCESS_SECRET`. No browser, no session file.
4. **Rate limit strategy** — catch `tweepy.TooManyRequests` (429), log `RATE_LIMITED`, defer to next cycle. Never retry 429 immediately.
5. **Mention polling opt-in** — `TWITTER_MENTION_POLLING=false` (default); gracefully disabled if API tier restriction detected.
6. **Error taxonomy** — maps Tweepy exceptions to internal codes: `AUTH_INVALID`, `RATE_LIMITED`, `VALIDATION_ERROR`, `IMAGE_MISSING`, `API_ERROR`, `TIER_RESTRICTED`.
7. **Orchestrator design (Phase 9)** — `watchdog` filesystem event monitoring preferred over polling for instant file detection. Claude subprocess invoked via `subprocess.Popen(["claude", "--skill", "twitter_poster", ...])` or equivalent Claude Code CLI invocation. Ralph Wiggum Loop: after each subprocess completes, check for presence of output in `Plans/` or `Done/`; if absent, re-spawn subprocess with previous stdout appended as context; cap at 5 iterations; on cap exceeded, move original file to `Needs_Action/errors/`. Duplicate-processing guard: check `Plans/` and `Done/` for matching basename before each iteration. All orchestrator actions logged to `Logs/orchestrator.log` as `YYYY-MM-DD HH:MM:SS | ORCHESTRATOR | filename | action | detail`.

## Complexity Tracking

> No violations detected. Section left blank per policy.
