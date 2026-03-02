@echo off
echo =============================================
echo  Odoo 17 - Docker Compose Startup
echo =============================================
echo.

echo [1/3] Checking Docker daemon...
docker ps >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Docker is not running.
    echo.
    echo Please open Docker Desktop from the Start Menu and wait
    echo for the whale icon in the taskbar to turn green/white.
    echo Then run this script again.
    echo.
    pause
    exit /b 1
)
echo Docker OK.

echo.
echo [2/3] Creating odoo_addons directory if needed...
if not exist "odoo_addons" mkdir odoo_addons

echo.
echo [3/3] Starting Odoo 17 + PostgreSQL via Docker Compose...
docker compose -f docker-compose.odoo.yml up -d

echo.
echo =============================================
echo  Odoo is starting up (takes ~60-90 seconds)
echo  Open: http://localhost:8069
echo.
echo  Database setup:
echo    Database Name : ai_employee_db
echo    Master Password: admin
echo    Email         : admin@example.com
echo    Password      : admin
echo.
echo  To stop Odoo:
echo    docker compose -f docker-compose.odoo.yml down
echo =============================================
echo.
pause
