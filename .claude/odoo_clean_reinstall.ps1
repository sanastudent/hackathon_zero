# Odoo 17 Clean Reinstall Script
# Run as Administrator in PowerShell
# Fixes: Access Denied + PostgreSQL not found

#Requires -RunAsAdministrator

$ErrorActionPreference = 'Continue'

function Write-Step { param($n, $msg) Write-Host "" ; Write-Host "[$n] $msg" -ForegroundColor Cyan }
function Write-OK   { param($msg) Write-Host "    OK: $msg" -ForegroundColor Green }
function Write-WARN { param($msg) Write-Host "    WARN: $msg" -ForegroundColor Yellow }
function Write-FAIL { param($msg) Write-Host "    FAIL: $msg" -ForegroundColor Red }

$InstallerPath = "C:\Users\User\Downloads\odoo_17.0.latest.exe"
$OdooInstallDir = "C:\Program Files\Odoo 17.0.20260301"
$OdooServiceName = "odoo-server-17.0"

Write-Host "=============================================" -ForegroundColor Magenta
Write-Host " Odoo 17 Clean Reinstall" -ForegroundColor Magenta
Write-Host " Root cause: PostgreSQL not running + bad master password" -ForegroundColor Magenta
Write-Host "=============================================" -ForegroundColor Magenta

# --- PHASE 1: Stop Services ---
Write-Step "1/5" "Stopping Odoo service"
$svc = Get-Service -Name $OdooServiceName -ErrorAction SilentlyContinue
if ($svc) {
    if ($svc.Status -eq 'Running') {
        Stop-Service -Name $OdooServiceName -Force
        Start-Sleep -Seconds 3
        Write-OK "Service stopped"
    } else {
        Write-WARN "Service already stopped (status: $($svc.Status))"
    }
} else {
    Write-WARN "Service '$OdooServiceName' not found"
}

# Stop any stray postgres processes
Get-Process -Name "postgres" -ErrorAction SilentlyContinue | Stop-Process -Force
Write-OK "Phase 1 complete"

# --- PHASE 2: Uninstall Odoo ---
Write-Step "2/5" "Uninstalling Odoo 17"
$uninstaller = Join-Path $OdooInstallDir "Uninstall.exe"
if (Test-Path $uninstaller) {
    Write-Host "    Running: $uninstaller /S"
    $proc = Start-Process -FilePath $uninstaller -ArgumentList "/S" -Wait -PassThru
    Write-Host "    Uninstaller exit code: $($proc.ExitCode)"
    if ($proc.ExitCode -eq 0) {
        Write-OK "Odoo uninstalled"
    } else {
        Write-WARN "Uninstaller returned code $($proc.ExitCode) - continuing anyway"
    }
    Start-Sleep -Seconds 8
} else {
    Write-WARN "Uninstaller not found at: $uninstaller"
    Write-WARN "Odoo may have already been uninstalled or path differs"
}

# --- PHASE 3: Clean Leftover Files ---
Write-Step "3/5" "Cleaning leftover files"

$dirsToRemove = @(
    $OdooInstallDir,
    "C:\ProgramData\Odoo"
)

foreach ($dir in $dirsToRemove) {
    if (Test-Path $dir) {
        Write-Host "    Removing: $dir"
        try {
            Remove-Item $dir -Recurse -Force -ErrorAction Stop
            Write-OK "Removed $dir"
        } catch {
            Write-WARN "Could not fully remove $dir : $($_.Exception.Message)"
            Write-WARN "You may need to reboot and retry, or delete manually"
        }
    } else {
        Write-OK "Already gone: $dir"
    }
}

# Remove stale service entry if it survived
$svcExists = Get-Service -Name $OdooServiceName -ErrorAction SilentlyContinue
if ($svcExists) {
    Write-Host "    Removing stale service registration"
    sc.exe delete $OdooServiceName | Out-Null
    Write-OK "Service entry removed"
} else {
    Write-OK "Service entry already removed"
}

# Remove PostgreSQL leftovers if they exist (from previous partial installs)
$pgDirs = @(
    "C:\Program Files\PostgreSQL",
    "C:\ProgramData\PostgreSQL"
)
foreach ($dir in $pgDirs) {
    if (Test-Path $dir) {
        Write-Host "    Removing PostgreSQL leftover: $dir"
        Remove-Item $dir -Recurse -Force -ErrorAction SilentlyContinue
        Write-OK "Removed $dir"
    }
}

Write-OK "Phase 3 complete"

# --- PHASE 4: Fresh Install ---
Write-Step "4/5" "Installing Odoo 17 (with bundled PostgreSQL)"

if (-not (Test-Path $InstallerPath)) {
    Write-FAIL "Installer not found: $InstallerPath"
    Write-Host ""
    Write-Host "Download from: https://www.odoo.com/page/download" -ForegroundColor Yellow
    Write-Host "Then re-run this script." -ForegroundColor Yellow
    exit 1
}

Write-Host "    Installer: $InstallerPath"
Write-Host "    Size: $([math]::Round((Get-Item $InstallerPath).Length / 1MB, 1)) MB"
Write-Host ""
Write-Host "    IMPORTANT: The installer will open a GUI window." -ForegroundColor Yellow
Write-Host "    On the 'Select Components' screen, make sure" -ForegroundColor Yellow
Write-Host "    'PostgreSQL' is CHECKED (it should be by default)." -ForegroundColor Yellow
Write-Host ""
Write-Host "    Press ENTER to launch the installer, or Ctrl+C to cancel..."
Read-Host

$proc = Start-Process -FilePath $InstallerPath -Wait -PassThru
Write-Host "    Installer exit code: $($proc.ExitCode)"

if ($proc.ExitCode -eq 0) {
    Write-OK "Installation completed"
} else {
    Write-WARN "Installer returned code $($proc.ExitCode)"
    Write-WARN "Check for errors in the installer window"
}

# Allow services to start
Write-Host "    Waiting for services to initialize..."
Start-Sleep -Seconds 15

# --- PHASE 5: Verify ---
Write-Step "5/5" "Verifying installation"

# Check Odoo service
$odooSvc = Get-Service -Name "odoo*" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($odooSvc) {
    Write-OK "Odoo service found: $($odooSvc.Name) - $($odooSvc.Status)"
} else {
    Write-WARN "No Odoo service found yet. Wait and check services.msc"
}

# Check PostgreSQL service
$pgSvc = Get-Service -Name "postgresql*" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($pgSvc) {
    Write-OK "PostgreSQL service found: $($pgSvc.Name) - $($pgSvc.Status)"
} else {
    Write-WARN "No PostgreSQL service found. The installer may have used a different name."
    Get-Service | Where-Object { $_.DisplayName -match 'postgres' } | Select-Object Name, DisplayName, Status
}

# Check port 5432
$pg5432 = Get-NetTCPConnection -LocalPort 5432 -State Listen -ErrorAction SilentlyContinue
if ($pg5432) {
    Write-OK "PostgreSQL listening on port 5432"
} else {
    Write-WARN "Port 5432 not yet listening. Try: netstat -an | findstr 5432"
}

# Check port 8069
$odoo8069 = Get-NetTCPConnection -LocalPort 8069 -State Listen -ErrorAction SilentlyContinue
if ($odoo8069) {
    Write-OK "Odoo listening on port 8069"
} else {
    Write-WARN "Port 8069 not yet listening. Wait ~30s then check http://localhost:8069"
}

Write-Host ""
Write-Host "=============================================" -ForegroundColor Magenta
Write-Host " Done! Next steps:" -ForegroundColor Magenta
Write-Host "=============================================" -ForegroundColor Magenta
Write-Host ""
Write-Host " 1. Open http://localhost:8069" -ForegroundColor White
Write-Host " 2. Go to 'Manage Databases'" -ForegroundColor White
Write-Host " 3. Master password = 'admin' (default)" -ForegroundColor White
Write-Host " 4. Create your database" -ForegroundColor White
Write-Host ""
Write-Host " If you still get Access Denied:" -ForegroundColor Yellow
Write-Host "   Edit: C:\Program Files\Odoo 17.0*\server\odoo.conf" -ForegroundColor Yellow
Write-Host "   Set:  admin_passwd = admin" -ForegroundColor Yellow
Write-Host "   Then restart the Odoo service." -ForegroundColor Yellow
Write-Host ""
