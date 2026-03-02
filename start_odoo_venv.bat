@echo off
echo =============================================
echo  Odoo 19 - Direct venv Startup
echo =============================================
echo.

set ODOO_DIR=C:\Users\User\Desktop\odoo19
set VENV=%ODOO_DIR%\odoo-venv\Scripts\activate.bat
set ODOO_BIN=%ODOO_DIR%\odoo-bin
set ODOO_CONF=%ODOO_DIR%\odoo.conf

echo [1/3] Checking installation at %ODOO_DIR% ...
if not exist "%ODOO_DIR%" (
    echo ERROR: Odoo not found at %ODOO_DIR%
    pause
    exit /b 1
)
echo Found.

echo.
echo [2/3] Activating virtual environment...
if not exist "%VENV%" (
    echo ERROR: Virtual environment not found at %VENV%
    echo Is the venv named 'odoo-venv'? Check directory and update this script.
    pause
    exit /b 1
)
call "%VENV%"
echo Activated.

echo.
echo [3/3] Starting Odoo server...
echo.
echo  URL  : http://localhost:8069
echo  DB   : ai_employee_db
echo  User : admin
echo.
echo  Press Ctrl+C to stop the server.
echo =============================================
echo.

cd /d "%ODOO_DIR%"
if exist "%ODOO_CONF%" (
    python odoo-bin -c odoo.conf
) else (
    echo WARNING: odoo.conf not found, starting with defaults...
    python odoo-bin --http-port=8069
)

pause
