$env:PYTHONUNBUFFERED = "1"
$env:ODOO_URL = "http://localhost:8069"
$env:ODOO_DB = "ai_employee"
$env:ODOO_USER = "rsana6448@gmail.com"
$env:ODOO_PASSWORD = "admin"

Set-Location "C:\Users\User\Desktop\hackathon_zero"

# Simulate Claude Code: stdin from null, capture stderr
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = "python"
$psi.Arguments = ".claude/odoo_mcp.py"
$psi.RedirectStandardInput = $true
$psi.RedirectStandardError = $true
$psi.RedirectStandardOutput = $false
$psi.UseShellExecute = $false
$psi.WorkingDirectory = "C:\Users\User\Desktop\hackathon_zero"
$psi.EnvironmentVariables["ODOO_DB"] = "ai_employee"
$psi.EnvironmentVariables["ODOO_USER"] = "rsana6448@gmail.com"
$psi.EnvironmentVariables["ODOO_PASSWORD"] = "admin"
$psi.EnvironmentVariables["PYTHONUNBUFFERED"] = "1"

$proc = [System.Diagnostics.Process]::Start($psi)
$proc.StandardInput.Close()  # close stdin like MCP host would on startup

Start-Sleep 4

$stderr = $proc.StandardError.ReadToEnd()
Write-Host "=== STDERR ==="
Write-Host $stderr

if ($proc.HasExited) {
    Write-Host "Process exited with code: $($proc.ExitCode)"
} else {
    Write-Host "Process still running (PID $($proc.Id)) - good sign"
    Stop-Process -Id $proc.Id -Force
}
