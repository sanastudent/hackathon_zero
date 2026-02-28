# Implementation Plan: Silver Tier AI Employee

**Branch**: `002-silver-tier` | **Date**: 2026-02-14 | **Spec**: [specs/002-silver-tier/spec.md](../002-silver-tier/spec.md)
**Input**: Feature specification from `/specs/002-silver-tier/spec.md`

## Summary

Silver Tier extends the Bronze AI Employee with external integrations (Gmail, LinkedIn) gated by a human-in-the-loop approval workflow, plus scheduled reporting (daily briefings, weekly summaries). All external actions route through MCP servers; approval is enforced via a file-based state machine in `Pending_Approval/`. The architecture adds 4 new Agent Skills, enhances the Dashboard and watcher system, and introduces scheduled operations via OS-native task schedulers.

## Technical Context

**Language/Version**: Bash (watcher scripts), PowerShell (Windows watcher/scheduler), Markdown (skills, data files)
**Primary Dependencies**: Claude Code CLI, MCP SDK (`mcp[cli]` with FastMCP), Gmail API, LinkedIn Share API
**Storage**: File-based (Obsidian vault: Needs_Action/, Plans/, Pending_Approval/, Done/, Logs/)
**Testing**: Manual acceptance testing per scenario + watcher integration tests
**Target Platform**: Windows 10 Pro (primary), with Bash fallback for cross-platform
**Project Type**: Single project - Agent skill definitions + watcher scripts + MCP server configs
**Performance Goals**: Approval→execution <2 min, Gmail polling ≤5 min, Dashboard update <30s
**Constraints**: No database, no external services beyond Gmail/LinkedIn MCP, all credentials in `.env` only
**Scale/Scope**: Single user, 10-50 emails/day, 1-5 LinkedIn posts/week, <20 approval queue items

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### Pre-Research Gate (Phase 0)

| Principle | Check | Status |
|-----------|-------|--------|
| I. Human-in-the-Loop | All external actions require approval_processor skill. No bypass. | ✅ PASS |
| II. MCP-First Architecture | Gmail via Gmail MCP server, LinkedIn via custom FastMCP server. No direct API calls. | ✅ PASS |
| III. Progressive Autonomy | Bronze capabilities preserved. Silver features include dry-run validation. | ✅ PASS |
| IV. Audit Everything | Extended log format with external IDs. All actions logged to actions.log. | ✅ PASS |
| V. Fail Safely | Retry once → escalate. Errors to Needs_Action/errors/. No silent failures. | ✅ PASS |
| Security | Credentials in .env only. Log sanitization. MCP servers local-only. | ✅ PASS |

### Post-Design Gate (Phase 1)

| Principle | Check | Status |
|-----------|-------|--------|
| I. Human-in-the-Loop | Approval state machine fully designed. File-based with 3 states. Batch support included. | ✅ PASS |
| II. MCP-First Architecture | Gmail MCP (4 tools) + LinkedIn MCP (2 tools) defined. Tool contracts in contracts/. | ✅ PASS |
| III. Progressive Autonomy | All Bronze skills unchanged. New skills additive only. Rollback = remove Pending_Approval/ and Silver skills. | ✅ PASS |
| IV. Audit Everything | 11 new action types defined. External IDs captured. Log format backward-compatible. | ✅ PASS |
| V. Fail Safely | Error flows designed for every external action. Retry + escalate + quarantine. | ✅ PASS |
| Security | OAuth credentials in .env. PII sanitization in logs. Integration revocation supported. | ✅ PASS |

**GATE RESULT**: ✅ ALL GATES PASS — No violations. Proceeding.

## Project Structure

### Documentation (this feature)

```text
specs/002-silver-tier/
├── plan.md              # This file
├── research.md          # Phase 0 output (COMPLETE)
├── data-model.md        # Phase 1 output (COMPLETE)
├── quickstart.md        # Phase 1 output (COMPLETE)
├── contracts/           # Phase 1 output (COMPLETE)
│   ├── gmail-mcp-tools.md
│   ├── linkedin-mcp-tools.md
│   ├── approval-processor-api.md
│   └── skill-interfaces.md
└── tasks.md             # Phase 2 output (created by /sp.tasks)
```

### Source Code (repository root)

```text
# Silver Tier additions to existing vault structure
.claude/
├── skills/
│   ├── email_draft_responder.md    # Bronze (preserved)
│   ├── plan_generator.md           # Bronze (preserved)
│   ├── completion_verifier.md      # Bronze (preserved)
│   ├── dashboard_updater.md        # Bronze (enhanced for Silver)
│   ├── email_sender.md             # NEW: Silver - Send approved emails via Gmail MCP
│   ├── linkedin_poster.md          # NEW: Silver - Draft and publish LinkedIn posts
│   ├── approval_processor.md       # NEW: Silver - Manage approval queue
│   └── weekly_summarizer.md        # NEW: Silver - Daily briefings + weekly summaries
├── gmail_filters.txt               # NEW: Configurable email filter list
├── schedule_config.txt             # NEW: Scheduled operation times
├── watcher_state.txt               # ENHANCED: Sectioned for multi-watcher
├── watcher.sh                      # ENHANCED: Multi-watcher with Gmail support
├── watcher.ps1                     # ENHANCED: Multi-watcher with Gmail support
└── mcp_config.json                 # NEW: MCP server configuration

Pending_Approval/                   # NEW: Approval queue folder
├── .gitkeep
└── [AWAITING]_*.md                 # Items awaiting human decision

Logs/
└── actions.log                     # ENHANCED: Extended format with external IDs

.env                                # NEW: OAuth credentials (Gmail + LinkedIn)
```

**Structure Decision**: Extends existing Bronze vault structure. No new source code directories — Silver Tier operates through Agent Skills (markdown definitions), watcher scripts (Bash/PowerShell), and MCP server configurations. This is consistent with the file-based, no-database architecture.

## Implementation Phases

### Phase A: Foundation (Approval Workflow + Folder Structure)
**Priority**: P1 | **Dependencies**: Bronze Tier complete

1. Create `Pending_Approval/` folder with `.gitkeep`
2. Create `Needs_Action/errors/` folder with `.gitkeep`
3. Create `approval_processor.md` skill definition
4. Implement approval state machine (submit/approve/reject/batch)
5. Extend `actions.log` format with optional EXTERNAL_ID column
6. Enhance `dashboard_updater.md` with approval queue + service status sections
7. Update `watcher_state.txt` format to sectioned multi-watcher

**Acceptance**: Drafts can move Plans/ → Pending_Approval/ → Done/ or back to Plans/. All transitions logged.

### Phase B: Gmail Integration (Send + Monitor)
**Priority**: P1 | **Dependencies**: Phase A complete

1. Configure Gmail MCP server in `.claude/mcp_config.json`
2. Set up OAuth2 credentials in `.env` (documented in quickstart)
3. Create `email_sender.md` skill definition
4. Integrate email_sender with approval_processor (approved → send)
5. Create Gmail watcher logic (poll inbox → create task files)
6. Create `.claude/gmail_filters.txt` with empty default
7. Enhance watcher scripts for multi-watcher support
8. Add Gmail connection status to Dashboard

**Acceptance**: Approved emails sent via Gmail MCP. Inbox emails create task files in Needs_Action/.

### Phase C: LinkedIn Integration
**Priority**: P2 | **Dependencies**: Phase A complete

1. Build custom LinkedIn FastMCP server (or configure community server)
2. Set up LinkedIn OAuth2 credentials in `.env`
3. Create `linkedin_poster.md` skill definition (draft + post modes)
4. Integrate linkedin_poster with approval_processor
5. Enhance watcher to detect `linkedin_*.md` files
6. Add LinkedIn connection status to Dashboard

**Acceptance**: Approved LinkedIn drafts posted via MCP. Post URL logged.

### Phase D: Scheduled Operations
**Priority**: P3 | **Dependencies**: Phases A-C complete

1. Create `weekly_summarizer.md` skill (daily briefing + weekly summary modes)
2. Create `.claude/schedule_config.txt` with defaults
3. Create Windows Task Scheduler tasks (daily 8 AM, weekly Monday 9 AM)
4. Implement daily briefing generation logic
5. Implement weekly summary with trend comparison
6. Add schedule status to Dashboard

**Acceptance**: Briefings/summaries generated on schedule with accurate metrics.

### Phase E: Integration Testing + Hardening
**Priority**: P1 | **Dependencies**: All phases

1. End-to-end test: email arrive → draft → approve → send → dashboard
2. End-to-end test: LinkedIn content request → draft → approve → post
3. Test concurrent watchers (filesystem + Gmail)
4. Test failure scenarios (MCP down, invalid credentials, rate limits)
5. Test approval timeout alerts (>24h items)
6. Verify all Bronze functionality preserved (zero regressions)
7. Test integration revocation (disable Gmail, disable LinkedIn)
8. Security audit: credentials in .env only, no PII in logs

**Acceptance**: All 14 Success Criteria (SC-001 through SC-014) verified.

## Key Architecture Decisions

| Decision | Choice | Rationale | Reference |
|----------|--------|-----------|-----------|
| External integration protocol | MCP servers | Constitution Principle II mandate | research.md R1, R2 |
| Approval mechanism | File-based state machine | Extends Bronze folder-as-state pattern | research.md R3 |
| Scheduling | OS-native (Task Scheduler) | No custom daemon; battle-tested | research.md R4 |
| Multi-watcher | Independent with sectioned state | Fault isolation per Principle V | research.md R5 |
| Audit logging | Extended format with external IDs | Backward-compatible with Bronze | research.md R6 |
| Gmail access | Gmail API via MCP | OAuth2, supports read+send+mark-read | research.md R1 |
| LinkedIn access | Custom FastMCP + Share API | Self-serve API, text posts only | research.md R2 |

## Complexity Tracking

> No constitution violations detected. No justifications needed.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| (none)    | —          | —                                   |

## Risks

1. **Gmail/LinkedIn OAuth setup friction** — One-time setup but requires developer console access. Mitigated by step-by-step quickstart guide.
2. **LinkedIn token expiry (60 days)** — Manual refresh in Silver Tier. Mitigated by Dashboard connection status alerts.
3. **MCP server availability** — Community MCP servers may have bugs or lag behind API changes. Mitigated by custom FastMCP fallback option.

## Follow-ups

- Calendar MCP integration (deferred to Gold Tier per OOS-001)
- LinkedIn image/video posts (requires Marketing API partner approval)
- Automated token refresh for LinkedIn (Gold Tier enhancement)

---

**Document Version**: 1.0
**Last Updated**: 2026-02-14
