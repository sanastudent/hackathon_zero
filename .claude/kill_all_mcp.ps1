$keywords = @("odoo_mcp", "whatsapp_fastmcp", "gmail_fastmcp", "facebook_mcp", "instagram_mcp")
$procs = Get-WmiObject Win32_Process | Where-Object { $_.Name -eq "python.exe" }
$killed = 0
foreach ($p in $procs) {
    foreach ($kw in $keywords) {
        if ($p.CommandLine -like "*$kw*") {
            Write-Host "Killing PID=$($p.ProcessId) $kw"
            Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
            $killed++
        }
    }
}
Write-Host "Killed $killed MCP processes."
