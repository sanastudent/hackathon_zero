# setup_odoo.ps1 - Docker setup for Odoo 17 Community Edition
# ASCII-only characters for PS 5.1 compatibility (no BOM required)
#
# Usage:
#   .\setup_odoo.ps1                          # defaults: db=ai_employee_db, port=8069
#   .\setup_odoo.ps1 -Port 8070               # use alternate port
#   .\setup_odoo.ps1 -MaxWait 180             # wait longer for slow machines

param(
    [string]$DbName    = "ai_employee_db",
    [string]$AdminPass = "admin",
    [int]   $Port      = 8069,
    [int]   $MaxWait   = 120
)

$ErrorActionPreference = "Stop"
$ContainerName = "odoo19"
$PgName        = "odoo19-db"
$OdooImage     = "odoo:17"

# ---------------------------------------------------------------------------
# Helper: write timestamped log line
# ---------------------------------------------------------------------------
function Write-Log {
    param([string]$Msg, [string]$Level = "INFO")
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $color = switch ($Level) {
        "ERROR" { "Red"    }
        "WARN"  { "Yellow" }
        default { "White"  }
    }
    Write-Host "[$ts] [$Level] $Msg" -ForegroundColor $color
}

# ---------------------------------------------------------------------------
# Helper: print manual fallback instructions and exit
# ---------------------------------------------------------------------------
function Show-Fallback {
    Write-Host ""
    Write-Host "======================================================" -ForegroundColor Cyan
    Write-Host "  MANUAL FALLBACK: Run Odoo without Docker" -ForegroundColor Cyan
    Write-Host "======================================================" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Option A: Odoo.sh (cloud, no install)"
    Write-Host "  1. Visit https://www.odoo.sh and sign up for a free trial."
    Write-Host "  2. Update .env: ODOO_URL=https://your-instance.odoo.sh"
    Write-Host ""
    Write-Host "Option B: Windows installer"
    Write-Host "  1. Download from https://www.odoo.com/page/download (choose Community)"
    Write-Host "  2. Run the .exe installer (installs Odoo + PostgreSQL bundled)."
    Write-Host "  3. Odoo starts automatically on http://localhost:8069"
    Write-Host "  4. Create a database named 'ai_employee_db' at /web/database/manager"
    Write-Host ""
    Write-Host "Option C: WSL2 + Docker (if Docker Desktop won't start)"
    Write-Host "  1. Open WSL2 terminal and run:"
    Write-Host "     docker run -d --name odoo19-db -e POSTGRES_USER=odoo -e POSTGRES_PASSWORD=odoo postgres:15"
    Write-Host "     docker run -d --name odoo19 --link odoo19-db:db -p 8069:8069 odoo:17"
    Write-Host "  2. Wait ~30s then open http://localhost:8069"
    Write-Host ""
    Write-Host "After any option: update .env with ODOO_URL, ODOO_DB, ODOO_USER, ODOO_PASSWORD"
    Write-Host "======================================================" -ForegroundColor Cyan
    exit 1
}

# ---------------------------------------------------------------------------
# 1. Check Docker daemon
# ---------------------------------------------------------------------------
Write-Log "Checking Docker daemon..."
try {
    $dockerInfo = docker info 2>&1
    if ($LASTEXITCODE -ne 0) { throw "exit $LASTEXITCODE" }
    Write-Log "Docker is running."
} catch {
    Write-Log "Docker is not running or not installed: $_" "ERROR"
    Write-Log "Start Docker Desktop, wait for it to fully initialise, then retry." "ERROR"
    Show-Fallback
}

# ---------------------------------------------------------------------------
# 2. Check port 8069 is free
# ---------------------------------------------------------------------------
Write-Log "Checking if port $Port is already in use..."
$portCheck = netstat -ano 2>&1 | Select-String ":$Port\s"
if ($portCheck) {
    # Check whether the occupying process is our own Odoo container
    $runningOdoo = docker ps --filter "name=^/${ContainerName}$" --filter "status=running" --format "{{.Names}}" 2>&1
    if ($runningOdoo -match $ContainerName) {
        Write-Log "Port $Port is used by existing Odoo container '$ContainerName'. Will reuse." "WARN"
    } else {
        Write-Log "Port $Port is already in use by another process:" "ERROR"
        $portCheck | ForEach-Object { Write-Log "  $_" "ERROR" }
        Write-Log "Either stop the other process or rerun with: .\setup_odoo.ps1 -Port 8070" "ERROR"
        exit 1
    }
} else {
    Write-Log "Port $Port is free."
}

# ---------------------------------------------------------------------------
# 3. Ensure PostgreSQL sidecar is running
# ---------------------------------------------------------------------------
function Ensure-Postgres {
    $pgExists = docker ps -a --filter "name=^/${PgName}$" --format "{{.Names}}" 2>&1
    if ($pgExists -notmatch $PgName) {
        Write-Log "Starting PostgreSQL container ($PgName)..."
        docker run -d `
            --name $PgName `
            -e POSTGRES_USER=odoo `
            -e POSTGRES_PASSWORD=odoo `
            -e POSTGRES_DB=postgres `
            postgres:15 | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Log "Failed to start PostgreSQL container." "ERROR"
            Show-Fallback
        }
        Write-Log "PostgreSQL started. Waiting 6s for it to initialise..."
        Start-Sleep -Seconds 6
    } else {
        $pgRunning = docker ps --filter "name=^/${PgName}$" --filter "status=running" --format "{{.Names}}" 2>&1
        if ($pgRunning -notmatch $PgName) {
            Write-Log "Starting existing PostgreSQL container..."
            docker start $PgName | Out-Null
            Start-Sleep -Seconds 4
        }
        Write-Log "PostgreSQL container is available."
    }
}

# ---------------------------------------------------------------------------
# 4. Start or reuse Odoo container
# ---------------------------------------------------------------------------
$existing = docker ps -a --filter "name=^/${ContainerName}$" --format "{{.Names}}" 2>&1
if ($existing -match $ContainerName) {
    $running = docker ps --filter "name=^/${ContainerName}$" --filter "status=running" --format "{{.Names}}" 2>&1
    if ($running -match $ContainerName) {
        Write-Log "Container '$ContainerName' is already running on port $Port."
    } else {
        Write-Log "Container '$ContainerName' exists but stopped. Ensuring Postgres then starting..."
        Ensure-Postgres
        docker start $ContainerName | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Log "Failed to start container '$ContainerName'." "ERROR"
            Write-Log "Recent logs:" "ERROR"
            docker logs --tail 30 $ContainerName 2>&1 | ForEach-Object { Write-Log "  | $_" "ERROR" }
            Show-Fallback
        }
        Write-Log "Container '$ContainerName' started."
    }
} else {
    # Pull image
    Write-Log "Pulling image: $OdooImage ..."
    docker pull $OdooImage
    if ($LASTEXITCODE -ne 0) {
        Write-Log "Failed to pull $OdooImage. Check internet connection." "ERROR"
        Show-Fallback
    }
    Write-Log "Image pulled."

    Ensure-Postgres

    Write-Log "Starting Odoo container ($ContainerName) on port $Port ..."
    docker run -d `
        --name $ContainerName `
        --link "${PgName}:db" `
        -p "${Port}:8069" `
        -e HOST=db `
        -e USER=odoo `
        -e PASSWORD=odoo `
        $OdooImage | Out-Null

    if ($LASTEXITCODE -ne 0) {
        Write-Log "Failed to start Odoo container." "ERROR"
        Show-Fallback
    }
    Write-Log "Odoo container started."
}

# ---------------------------------------------------------------------------
# 5. Wait for Odoo HTTP health check
# ---------------------------------------------------------------------------
Write-Log "Waiting up to ${MaxWait}s for Odoo at http://localhost:${Port} ..."
$elapsed = 0
$ready   = $false
while ($elapsed -lt $MaxWait) {
    try {
        $resp = Invoke-WebRequest -Uri "http://localhost:${Port}/web/database/selector" `
                                  -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop
        if ($resp.StatusCode -eq 200) {
            $ready = $true
            break
        }
    } catch {
        # Still starting
    }
    Write-Log "  not ready yet (${elapsed}s elapsed)..."
    Start-Sleep -Seconds 5
    $elapsed += 5
}

if (-not $ready) {
    Write-Log "Odoo did not respond within ${MaxWait}s." "ERROR"
    Write-Log "" "ERROR"
    Write-Log "--- Last 40 lines of container logs: ---" "ERROR"
    docker logs --tail 40 $ContainerName 2>&1 | ForEach-Object { Write-Log "  | $_" "ERROR" }
    Write-Log "--- End of logs ---" "ERROR"
    Write-Log "" "ERROR"
    Write-Log "Container status:" "ERROR"
    docker ps -a --filter "name=^/${ContainerName}$" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}" 2>&1 `
        | ForEach-Object { Write-Log "  $_" "ERROR" }
    Show-Fallback
}
Write-Log "Odoo is available after ${elapsed}s."

# ---------------------------------------------------------------------------
# 6. Create database (idempotent)
# ---------------------------------------------------------------------------
Write-Log "Checking / creating database '$DbName' ..."

$listBody = '{"jsonrpc":"2.0","method":"call","id":1,"params":{}}'
try {
    $listResp    = Invoke-RestMethod -Uri "http://localhost:${Port}/web/database/list" `
                                     -Method Post -ContentType "application/json" `
                                     -Body $listBody -TimeoutSec 15
    $existingDbs = $listResp.result
} catch {
    Write-Log "Could not list databases (Odoo still initialising?). Skipping DB pre-check." "WARN"
    $existingDbs = @()
}

if ($existingDbs -contains $DbName) {
    Write-Log "Database '$DbName' already exists."
} else {
    Write-Log "Creating database '$DbName' (60-90 seconds on first run)..."
    $createParams = @{
        master_pwd   = "admin"
        name         = $DbName
        lang         = "en_US"
        password     = $AdminPass
        login        = "admin"
        country_code = "gb"
        phone        = ""
        demo         = $false
    }
    $createBody = (@{ jsonrpc = "2.0"; method = "call"; id = 2; params = $createParams } | ConvertTo-Json -Depth 5)
    try {
        $createResp = Invoke-RestMethod -Uri "http://localhost:${Port}/web/database/create" `
                                        -Method Post -ContentType "application/json" `
                                        -Body $createBody -TimeoutSec 120
        if ($createResp.result) {
            Write-Log "Database '$DbName' created successfully."
        } else {
            $errMsg = $createResp.error.data.message
            if ($errMsg -match "already exists") {
                Write-Log "Database already exists (concurrent create). Continuing."
            } else {
                Write-Log "Unexpected DB creation response: $($createResp | ConvertTo-Json -Depth 3)" "WARN"
                Write-Log "Create database manually at: http://localhost:${Port}/web/database/manager" "WARN"
            }
        }
    } catch {
        Write-Log "DB creation request failed: $_" "WARN"
        Write-Log "Create database manually at: http://localhost:${Port}/web/database/manager" "WARN"
    }
}

# ---------------------------------------------------------------------------
# 7. Final status
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host "  Odoo setup complete!" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green
Write-Log "  Container : $ContainerName"
Write-Log "  URL       : http://localhost:$Port"
Write-Log "  Database  : $DbName"
Write-Log "  Login     : admin / $AdminPass"
Write-Host ""
Write-Log "Useful commands:"
Write-Log "  docker ps                         - confirm container is running"
Write-Log "  docker logs $ContainerName        - view Odoo logs"
Write-Log "  docker logs $PgName               - view Postgres logs"
Write-Log "  docker stop $ContainerName        - stop Odoo"
Write-Log "  docker start $ContainerName       - restart Odoo"
Write-Host ""
Write-Log "Next: open http://localhost:$Port in your browser and log in."
Write-Log "Then in Claude: 'how many unpaid invoices do we have?'"
Write-Host "============================================================" -ForegroundColor Green
