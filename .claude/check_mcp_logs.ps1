$logPaths = @(
  "$env:USERPROFILE\AppData\Local\Claude\Logs",
  "$env:USERPROFILE\AppData\Roaming\Claude\Logs",
  "$env:USERPROFILE\.claude\logs",
  "C:\Users\User\Desktop\hackathon_zero\Logs"
)
foreach ($p in $logPaths) {
  if (Test-Path $p) {
    Write-Host "=== $p ==="
    Get-ChildItem $p | Select-Object Name, LastWriteTime
  }
}
