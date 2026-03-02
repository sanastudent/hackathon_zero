# Tasks: Odoo Clean Reinstall

Feature: odoo-clean-reinstall
Created: 2026-03-02

## Root Cause (Diagnosed)

Two issues found from odoo.log:
1. **Access Denied** — `check_super()` rejects master password; hash in `odoo.conf` doesn't match what user enters
2. **Connection Failed** — PostgreSQL NOT running on port 5432; no pg service found on machine

Odoo 17.0.20260301 installed at `C:\Program Files\Odoo 17.0.20260301\` via NSSM service.
No PostgreSQL found anywhere — bundled PG was either not installed or is missing.

## Tasks

### Phase 1 — Stop Services
- [X] T01 — Stop `odoo-server-17.0` Windows service
  - Command: `Stop-Service -Name "odoo-server-17.0" -Force`

### Phase 2 — Uninstall Odoo
- [X] T02 — Run Odoo Uninstall.exe silently
  - Command: `& "C:\Program Files\Odoo 17.0.20260301\Uninstall.exe" /S`
  - Wait for process exit

### Phase 3 — Clean Leftovers
- [X] T03 — Remove Odoo Program Files directory if still exists
  - Path: `C:\Program Files\Odoo 17.0.20260301`
- [X] T04 — Remove Odoo data/sessions directory if still exists
  - Path: `C:\ProgramData\Odoo` (if present)
- [X] T05 — Remove NSSM service registration if still present
  - Command: `sc delete odoo-server-17.0`

### Phase 4 — Fresh Install
- [X] T06 — Run Odoo 17.0 installer
  - Installer: `C:\Users\User\Downloads\odoo_17.0.latest.exe`
  - Mode: silent `/S` or interactive (interactive recommended to confirm PostgreSQL selection)
  - Installer handles bundled PostgreSQL installation

### Phase 5 — Verify
- [ ] T07 — Verify PostgreSQL service running on port 5432
- [ ] T08 — Verify Odoo service running and accessible at http://localhost:8069
- [ ] T09 — Confirm database creation succeeds with default master password `admin`

## Implementation Script

See: `.claude/odoo_clean_reinstall.ps1`

Run as Administrator from PowerShell.

## Alternative: Quick Fix (No Reinstall)

If reinstall is too disruptive, the master password can be reset:
1. Stop Odoo service
2. Edit `C:\Program Files\Odoo 17.0.20260301\server\odoo.conf`
3. Set `admin_passwd = admin` (plaintext, Odoo will hash on first use)
4. Install PostgreSQL 15/16 separately from https://www.postgresql.org/download/windows/
5. Create `openpg` user with createdb privilege
6. Restart Odoo service
