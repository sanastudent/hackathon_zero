$env:PYTHONUNBUFFERED = "1"
$env:ODOO_URL = "http://localhost:8069"
$env:ODOO_DB = "ai_employee"
$env:ODOO_USER = "rsana6448@gmail.com"
$env:ODOO_PASSWORD = "admin"

Set-Location "C:\Users\User\Desktop\hackathon_zero"
$proc = Start-Process python -ArgumentList ".claude/odoo_mcp.py" -PassThru -NoNewWindow -RedirectStandardError "C:\Users\User\Desktop\hackathon_zero\Logs\odoo_mcp_test.log" -Wait:$false
Start-Sleep 5
if (!$proc.HasExited) {
    Write-Host "MCP started OK (PID $($proc.Id))"
    Stop-Process -Id $proc.Id -Force
} else {
    Write-Host "MCP crashed with exit code: $($proc.ExitCode)"
}
Write-Host "--- stderr ---"
Get-Content "C:\Users\User\Desktop\hackathon_zero\Logs\odoo_mcp_test.log" -ErrorAction SilentlyContinue
