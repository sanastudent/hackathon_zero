$logFile = "C:\Users\User\.claude\debug\6e98a466-f451-4cf4-83c7-b918415e8e63.txt"
$patterns = @("mcp", "MCP", "odoo", "spawn", "server", "failed", "error")

Get-Content $logFile | Where-Object {
    $line = $_
    $patterns | Where-Object { $line -imatch $_ }
} | Select-Object -First 100
