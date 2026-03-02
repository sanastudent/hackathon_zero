$env:ODOO_DB = "ai_employee"
$env:ODOO_USER = "rsana6448@gmail.com"
$env:ODOO_PASSWORD = "admin"
$env:PYTHONUNBUFFERED = "1"

Set-Location "C:\Users\User\Desktop\hackathon_zero"

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = "python"
$psi.Arguments = ".claude/odoo_mcp.py"
$psi.RedirectStandardInput = $true
$psi.RedirectStandardError = $true
$psi.RedirectStandardOutput = $true
$psi.UseShellExecute = $false
$psi.WorkingDirectory = "C:\Users\User\Desktop\hackathon_zero"

$proc = [System.Diagnostics.Process]::Start($psi)

# Send MCP initialize request
$initMsg = '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"test","version":"1.0"}}}'
$proc.StandardInput.WriteLine($initMsg)
Start-Sleep 2

# Read response
$proc.StandardOutput.BaseStream.ReadTimeout = 2000
try {
    $response = $proc.StandardOutput.ReadLine()
    Write-Host "RESPONSE: $response"
} catch {
    Write-Host "No response: $_"
}

$stderr = ""
while ($proc.StandardError.Peek() -ge 0) {
    $stderr += $proc.StandardError.ReadLine() + "`n"
}
Write-Host "STDERR: $stderr"

if (!$proc.HasExited) {
    Write-Host "Server alive - good"
    Stop-Process -Id $proc.Id -Force
} else {
    Write-Host "Server exited: $($proc.ExitCode)"
}
