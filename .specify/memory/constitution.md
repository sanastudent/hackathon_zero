<!--
  Sync Impact Report
  ==================
  Version change: 0.0.0 (unfilled template) → 1.0.0
  Modified principles:
    - [PRINCIPLE_1_NAME] → I. Human-in-the-Loop (NON-NEGOTIABLE)
    - [PRINCIPLE_2_NAME] → II. MCP-First Architecture
    - [PRINCIPLE_3_NAME] → III. Progressive Autonomy
    - [PRINCIPLE_4_NAME] → IV. Audit Everything
    - [PRINCIPLE_5_NAME] → V. Fail Safely
    - [PRINCIPLE_6_NAME] → removed (not needed)
  Added sections:
    - Security Requirements (replaces [SECTION_2_NAME])
    - Technology Stack (replaces [SECTION_3_NAME])
  Removed sections:
    - Placeholder sections [SECTION_2_NAME], [SECTION_3_NAME]
    - Placeholder principle 6 (user specified 5 principles)
  Templates requiring updates:
    - .specify/templates/plan-template.md ✅ no update needed (generic reference)
    - .specify/templates/spec-template.md ✅ no update needed (generic reference)
    - .specify/templates/tasks-template.md ✅ no update needed (generic reference)
    - .specify/templates/commands/*.md ✅ no files exist
  Follow-up TODOs: none
-->

# Personal AI Employee Constitution

## Silver Tier - Autonomous Agent Framework v1.0

**Project:** Personal AI Employee Hackathon 2026
**Tier:** SILVER (Functional Assistant)
**Engine:** Claude Code
**Memory:** Obsidian Vault

## Core Principles

### I. Human-in-the-Loop (NON-NEGOTIABLE)

All external actions MUST require explicit human approval before execution.
No email sending, LinkedIn posting, or WhatsApp messaging happens without
approval through the `Pending_Approval/` workflow. Approval requests
expire after 24 hours and trigger Dashboard alerts when overdue.

- Every external action MUST pass through the approval_processor skill
- The system MUST NEVER bypass approval, even in batch operations
- Expired approvals MUST NOT auto-execute; human MUST re-approve
- Internal vault operations (file moves, logging, dashboard updates) do
  not require approval

### II. MCP-First Architecture

All external integrations MUST use Model Context Protocol (MCP) servers.
Each service (Gmail, LinkedIn, WhatsApp) has a dedicated MCP server with
standardized tools. MCP servers run locally only.

- New integrations MUST be implemented as MCP servers
- Each MCP server MUST operate independently; failure of one MUST NOT
  affect others
- MCP server credentials MUST be stored in `.env` only
- Direct API calls outside MCP are prohibited

### III. Progressive Autonomy

The system builds on the Bronze foundation. New capabilities activate only
after Bronze stability is proven. Each feature includes safety gates and
dry-run modes before going live.

- Bronze Tier capabilities MUST remain functional after Silver upgrade
- New Silver features MUST include a dry-run validation phase
- Tier progression requires explicit human command (`/promote-to-silver`)
- Feature rollback MUST be possible without data loss

### IV. Audit Everything

Every action, approval, and decision MUST be logged immutably to
`Logs/actions.log`. Logs include timestamp, actor, action, status, and
outcome. Log format: `YYYY-MM-DD HH:MM:SS | ACTION | TARGET | STATUS`.

- All external actions MUST log the external ID (message ID, post URL)
- Approval decisions MUST log the decision, timestamp, and user identity
- Log entries MUST NEVER contain credentials, API keys, or PII
- Logs are append-only; no deletion or modification permitted

### V. Fail Safely

All errors MUST be logged, quarantined, and reported to the user. No
silent failures are permitted. External action failures retry exactly
once, then escalate to human.

- Failed external actions move to `Needs_Action/errors/` with error report
- Retry logic: exactly one retry after 60 seconds, then escalate
- MCP connection failures pause the affected watcher and alert via Dashboard
- The system MUST continue operating with remaining healthy integrations

## Security Requirements

- All credentials MUST be stored in `.env` only (NEVER in vault files or logs)
- MCP servers MUST run locally only
- Approval MUST be required for ALL external sends (no bypass)
- Session files MUST be stored outside vault in `/Secure/`
- Dry-run MUST be the default mode for all new integrations
- Log sanitization MUST prevent credential or PII exposure
- Users MUST be able to revoke any integration at any time

## Technology Stack

- **MCP SDK**: `mcp[cli]` with FastMCP
- **Gmail**: Gmail API via MCP server
- **LinkedIn**: LinkedIn API via MCP server
- **WhatsApp**: Playwright MCP server
- **Scheduling**: Cron (Bash) / Task Scheduler (PowerShell)
- **State Management**: File-based (Needs_Action/, Plans/, Pending_Approval/, Done/)
- **Logging**: Append-only text file (Logs/actions.log)
- **Agent Skills**: Markdown-based skill definitions in `.claude/skills/`

## Governance

This constitution supersedes all other practices. Amendments require:

1. Documentation of the proposed change with rationale
2. Explicit human approval
3. Migration plan for existing workflows affected by the change

All PRs and reviews MUST verify compliance with these principles.
Complexity MUST be justified against the simplest viable alternative.

**Version**: 1.0.0 | **Ratified**: 2026-02-14 | **Last Amended**: 2026-02-14
