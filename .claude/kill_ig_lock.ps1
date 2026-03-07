$session = 'instagram_session'
Get-WmiObject Win32_Process | Where-Object {
    $_.CommandLine -like "*instagram_session*"
} | ForEach-Object {
    Write-Host "Killing PID $($_.ProcessId): $($_.Name)"
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
}
$lockFiles = @(
    "C:\Users\User\Desktop\hackathon_zero\Secure\instagram_session\lockfile",
    "C:\Users\User\Desktop\hackathon_zero\Secure\instagram_session\Default\LOCK",
    "C:\Users\User\Desktop\hackathon_zero\Secure\instagram_session\SingletonLock",
    "C:\Users\User\Desktop\hackathon_zero\Secure\instagram_session\SingletonSocket"
)
foreach ($f in $lockFiles) {
    if (Test-Path $f) {
        Remove-Item $f -Force -ErrorAction SilentlyContinue
        Write-Host "Removed: $f"
    }
}
Write-Host "Done"
