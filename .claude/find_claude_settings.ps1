$searchPaths = @(
    "$env:USERPROFILE\.claude",
    "$env:APPDATA\Claude",
    "$env:APPDATA\claude-code",
    "$env:LOCALAPPDATA\Claude",
    "$env:LOCALAPPDATA\claude-code",
    "$env:USERPROFILE\AppData\Roaming\Claude",
    "$env:USERPROFILE\AppData\Local\Claude"
)
foreach ($p in $searchPaths) {
    if (Test-Path $p) {
        Write-Host "FOUND: $p"
        Get-ChildItem $p -Recurse -Include "*.json","*.yaml","*.toml" -ErrorAction SilentlyContinue |
            Select-Object FullName | ForEach-Object { Write-Host "  $($_.FullName)" }
    }
}
