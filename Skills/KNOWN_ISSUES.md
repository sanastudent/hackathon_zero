# Known Issues - Bronze Tier

## Fixed During Validation

### Issue 1: PowerShell watcher.ps1 Join-Path compatibility
- **Severity**: Medium
- **Status**: Fixed
- **Description**: `Join-Path` with 3 arguments fails in Windows PowerShell 5.x
- **Fix**: Changed to nested `Join-Path` calls on line 9
- **Also fixed**: State-checking logic changed from `-notcontains` to `-notmatch` for partial string matching against `filename|timestamp|status` format

## Known Limitations

### 1. PowerShell watcher log encoding
- PowerShell `Out-File` writes UTF-16 by default, causing garbled entries in actions.log when mixed with Bash UTF-8 entries
- **Workaround**: Use Bash watcher (`watcher.sh`) via Git Bash on Windows
- **Future fix**: Add `-Encoding UTF8` to all `Out-File` calls in watcher.ps1

### 2. Watcher state file grows unbounded
- `.claude/watcher_state.txt` accumulates entries without cleanup
- **Workaround**: Periodically clear the file: `> .claude/watcher_state.txt`
- **Future fix**: Add state file rotation (Silver Tier)

### 3. No concurrent task processing
- Bronze Tier processes one task at a time via human invocation
- **By design**: Human-in-the-loop requirement
- **Future**: Silver Tier batch processing

### 4. Manual file cleanup required
- Done/ folder accumulates completed files without archival
- **Workaround**: Periodically move old files to an Archive/ folder
- **Future fix**: Silver Tier auto-archival after 90 days
