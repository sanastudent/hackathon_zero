---
id: "040"
title: Odoo Connection Test
stage: general
date: 2026-02-27
surface: agent
model: claude-sonnet-4-6
feature: none
branch: 004-fb-ig-playwright
user: User
command: "Use odoo to test connection"
labels: ["odoo","mcp","connection","diagnostic"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/odoo_mcp.py
  - .env
tests:
  - mcp__odoo__get_weekly_revenue (live call - failed, Odoo not running)
---

## Prompt

Use odoo to test connection

## Response snapshot

Called `get_weekly_revenue` MCP tool as a lightweight read-only connection test.

Result: `odoo_unreachable` — `[WinError 10061] No connection could be made because the target machine actively refused it`

Odoo is configured at `http://localhost:8069`, DB `ai_employee_db`, user `admin` (from `.env`).

The port is actively refusing connections — Odoo is either not started, not installed, or listening on a different port.

## Outcome

- Impact: Confirmed Odoo MCP tools are wired correctly; connection fails because local Odoo instance is not running
- Tests: Live MCP call to get_weekly_revenue returned odoo_unreachable error
- Files: .env (reviewed), .claude/odoo_mcp.py (reviewed)
- Next prompts: Start Odoo locally or update ODOO_URL in .env to point to a running instance, then re-test
- Reflection: MCP tool integration is healthy; infrastructure (Odoo server) needs to be started

## Evaluation notes (flywheel)

- Failure modes observed: Odoo not running at localhost:8069
- Graders run and results (PASS/FAIL): N/A
- Prompt variant (if applicable): N/A
- Next experiment: Start Odoo Docker container or update ODOO_URL to a remote instance
