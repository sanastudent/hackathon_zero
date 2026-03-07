$sessionDir = "C:\Users\User\Desktop\hackathon_zero\Secure\instagram_session"
$stateFile  = "$sessionDir\session_state.json"

# Kill any processes using the session directory
Get-WmiObject Win32_Process | Where-Object {
    $_.CommandLine -like "*instagram_session*"
} | ForEach-Object {
    Write-Host "Killing PID $($_.ProcessId): $($_.Name)"
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 1

# Back up session_state.json
$backup = "$sessionDir\session_state.json.bak"
if (Test-Path $stateFile) {
    Copy-Item $stateFile $backup -Force
    Write-Host "Backed up session_state.json"
}

# Remove corrupted Chromium profile data (everything except session_state.json and its backup)
Get-ChildItem $sessionDir -Exclude "session_state.json","session_state.json.bak" | ForEach-Object {
    Remove-Item $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "Removed: $($_.Name)"
}

# Restore session_state.json
if (Test-Path $backup) {
    Copy-Item $backup $stateFile -Force
    Write-Host "Restored session_state.json"
}

Write-Host "Profile reset complete. session_state.json preserved."
