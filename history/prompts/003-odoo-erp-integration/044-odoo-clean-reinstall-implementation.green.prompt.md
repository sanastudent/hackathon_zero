---
id: "044"
title: Odoo Clean Reinstall Implementation
stage: green
date: 2026-03-02
surface: agent
model: claude-sonnet-4-6
feature: odoo-clean-reinstall
branch: 004-fb-ig-playwright
user: User
command: /sp.implement --feature odoo-clean-reinstall
labels: ["odoo","postgresql","reinstall","windows","access-denied"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - specs/odoo-clean-reinstall/tasks.md
  - .claude/odoo_clean_reinstall.ps1
tests:
  - Manual: verify Odoo accessible at http://localhost:8069
  - Manual: verify PostgreSQL running on port 5432
  - Manual: verify database creation succeeds with master password 'admin'
---

## Prompt

--feature "odoo-clean-reinstall"

## TASK:
Completely uninstall and reinstall Odoo with PostgreSQL to fix "Access Denied" database creation error.

## STEPS:

### 1. Stop Odoo Service
Stop-Service -Name "odoo-server-17.0" -Force -ErrorAction SilentlyContinue

2. Uninstall Odoo
Run Odoo installer in uninstall mode

3. Remove PostgreSQL Leftover Files
Stop postgresql services, delete PostgreSQL folders

4. Clean Odoo Folder
Backup config, remove everything

Goal: Odoo accessible at http://localhost:8069 without "Access Denied" error

## Response snapshot

Diagnosed two root causes from odoo.log:

1. **Access Denied** — `check_super()` in `odoo/service/db.py:54` raises AccessDenied because the master password in the database creation form doesn't match the `admin_passwd` hash in odoo.conf (pbkdf2-sha512). This is NOT a PostgreSQL permissions issue.

2. **Connection to the database failed** — PostgreSQL is NOT installed/running. No pg service, no port 5432 listener, no PostgreSQL files anywhere on the machine. The Odoo 17.0.20260301 Windows installer appears to have not installed the bundled PostgreSQL.

Created:
- `specs/odoo-clean-reinstall/tasks.md` — phased task breakdown
- `.claude/odoo_clean_reinstall.ps1` — Admin PowerShell script that:
  - Phase 1: Stops odoo-server-17.0 service
  - Phase 2: Runs Uninstall.exe /S from C:\Program Files\Odoo 17.0.20260301\
  - Phase 3: Removes leftover dirs (Odoo + PostgreSQL) and stale service entry
  - Phase 4: Launches odoo_17.0.latest.exe installer interactively (prompts user to confirm PostgreSQL is checked)
  - Phase 5: Verifies services and ports after install

Also documented quick-fix alternative in tasks.md: reset admin_passwd to plaintext 'admin' in odoo.conf + install PostgreSQL separately.

## Outcome

- Impact: Provides clean reinstall script to fix Odoo with missing PostgreSQL + master password issue
- Tests: Manual verification required after script execution
- Files: specs/odoo-clean-reinstall/tasks.md, .claude/odoo_clean_reinstall.ps1
- Next prompts: Run the script as Admin, verify Odoo at localhost:8069, create first database
- Reflection: Root cause was cleaner than expected — no PG installed at all, plus master password unknown. Clean reinstall is the right approach.

## Evaluation notes (flywheel)

- Failure modes observed: None during script creation; runtime failures possible if UAC blocks uninstall
- Graders run and results (PASS/FAIL): n/a
- Prompt variant (if applicable): n/a
- Next experiment: Test /S silent flag on Odoo uninstaller; may need /SILENT or /VERYSILENT
