---
id: "042"
title: Start Odoo Locally Docker Setup
stage: general
date: 2026-03-01
surface: agent
model: claude-sonnet-4-6
feature: start-odoo-locally
branch: 004-fb-ig-playwright
user: User
command: /sp.implement --feature "start-odoo-locally"
labels: ["odoo","docker","setup","erp","infrastructure"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - docker-compose.odoo.yml
  - start_odoo.bat
  - odoo_addons/.gitkeep
tests:
  - "Manual: docker ps after Docker Desktop starts"
  - "Manual: http://localhost:8069 accessible after compose up"
  - "Manual: MCP tools respond after DB created"
---

## Prompt

--feature "start-odoo-locally"

## TASK:
Start Odoo locally using the existing installation.

## CURRENT STATUS:
- Odoo MCP server files ready
- .env configured
- Odoo installed at C:\Users\User\Desktop\odoo19
- Odoo service not running

## STEPS TO PERFORM:
1. Check Odoo Installation - cd C:\Users\User\Desktop\odoo19 / dir
2. Start Odoo Manually - activate venv, python odoo-bin -c odoo.conf
3. Verify in Browser - http://localhost:8069
4. Create Database - ai_employee_db / admin / admin@example.com / admin
5. Install Accounting Module

SUCCESS CRITERIA:
- Odoo running at http://localhost:8069
- Database created
- MCP tools connect successfully

## Response snapshot

Investigation revealed:
- C:\Users\User\Desktop\odoo19 contains ONLY the MCP client venv (mcp-server-odoo 0.4.5) — NOT Odoo itself
- C:\Users\User\Desktop\odoo is empty
- Odoo (odoo-bin) is NOT installed on the machine
- PostgreSQL IS running on :5432
- Docker IS installed (v29.2.1) but Docker Desktop daemon is not running (WSL2 docker-desktop distribution = Stopped)
- Docker Desktop launch via terminal failed silently (WSL2 backend issue)

User selected Docker Compose as installation method.

Created:
- docker-compose.odoo.yml — Odoo 17 + PostgreSQL 15 in containers, port 8069 exposed
- start_odoo.bat — one-click startup script with pre-flight check
- odoo_addons/.gitkeep — placeholder for custom addons

BLOCKER: Docker Desktop must be opened MANUALLY from Windows Start Menu (WSL2 backend cannot be started from terminal session without admin). Once Docker Desktop whale icon is solid white/green in taskbar, run: docker compose -f docker-compose.odoo.yml up -d

## Outcome

- Impact: Infrastructure files created; blocked on manual Docker Desktop start
- Tests: Manual verification required after Docker starts
- Files: docker-compose.odoo.yml, start_odoo.bat created
- Next prompts: "docker compose -f docker-compose.odoo.yml up -d" after Docker starts; then create ai_employee_db at http://localhost:8069
- Reflection: Odoo was never installed — only the MCP client venv existed. Docker Desktop has known WSL2 issue (fix_docker.ps1 exists). Manual UI launch required.

## Evaluation notes (flywheel)

- BLOCKER_TYPE: Manual action required (Docker Desktop must be opened by user)
- ROOT_CAUSE: WSL2 docker-desktop distribution stopped; cannot be restarted from non-admin terminal
- RESOLUTION_PATH: Open Docker Desktop from Start Menu → wait for green icon → run start_odoo.bat
