$keywords = @("odoo_mcp", "whatsapp_fastmcp", "gmail_fastmcp", "facebook_mcp", "instagram_mcp")
$procs = Get-WmiObject Win32_Process | Where-Object { $_.Name -eq "python.exe" }
foreach ($p in $procs) {
    foreach ($kw in $keywords) {
        if ($p.CommandLine -like "*$kw*") {
            Write-Host "PID=$($p.ProcessId)  CMD=$($p.CommandLine)"
        }
    }
}
