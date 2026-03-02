$procs = Get-WmiObject Win32_Process | Where-Object { $_.Name -eq "python.exe" }
foreach ($p in $procs) {
    if ($p.CommandLine -like "*odoo_mcp*") {
        Write-Host "ODOO MCP PID: $($p.ProcessId) CMD: $($p.CommandLine)"
    }
}
