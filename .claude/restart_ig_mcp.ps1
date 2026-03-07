$procs = Get-WmiObject Win32_Process | Where-Object {
    $_.CommandLine -like "*instagram_mcp*"
}
if ($procs) {
    $procs | ForEach-Object {
        Write-Host "Killing PID $($_.ProcessId): $($_.Name)"
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    }
    Write-Host "Instagram MCP server stopped. Claude Code will restart it on next call."
} else {
    Write-Host "No instagram_mcp process found."
}
