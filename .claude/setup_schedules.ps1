# Setup Scheduled Tasks for Silver Tier
# Creates Windows Task Scheduler entries for daily briefings and weekly summaries
# Run as Administrator: powershell -ExecutionPolicy Bypass -File .claude/setup_schedules.ps1

param(
    [switch]$Remove,
    [switch]$List,
    [switch]$DryRun
)

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ScheduleFile = Join-Path $PSScriptRoot "schedule_config.txt"

# Read schedule configuration
$Config = @{
    DailyBriefingTime = "08:00"
    WeeklySummaryTime = "09:00"
    WeeklySummaryDay  = "Monday"
    Timezone          = "US/Eastern"
}

if (Test-Path $ScheduleFile) {
    Get-Content $ScheduleFile | ForEach-Object {
        if ($_ -match "^([^#=]+)=(.+)$") {
            $key = $Matches[1].Trim()
            $val = $Matches[2].Trim()
            switch ($key) {
                "daily_briefing_time"  { $Config.DailyBriefingTime = $val }
                "weekly_summary_time"  { $Config.WeeklySummaryTime = $val }
                "weekly_summary_day"   { $Config.WeeklySummaryDay = $val }
                "timezone"             { $Config.Timezone = $val }
            }
        }
    }
}

$DailyTaskName = "SilverTier-DailyBriefing"
$WeeklyTaskName = "SilverTier-WeeklySummary"

# Parse time strings
$dailyHour, $dailyMinute = $Config.DailyBriefingTime -split ":"
$weeklyHour, $weeklyMinute = $Config.WeeklySummaryTime -split ":"

# Map day name to DayOfWeek value
$DayMap = @{
    "Monday"    = "MON"
    "Tuesday"   = "TUE"
    "Wednesday" = "WED"
    "Thursday"  = "THU"
    "Friday"    = "FRI"
    "Saturday"  = "SAT"
    "Sunday"    = "SUN"
}
$WeeklyDayCode = $DayMap[$Config.WeeklySummaryDay]
if (-not $WeeklyDayCode) { $WeeklyDayCode = "MON" }

# Claude Code command to invoke the weekly_summarizer skill
$ClaudeCmd = "claude"
$DailyArgs = "--print `"Use the weekly_summarizer skill in Mode 1 (Daily Briefing) to generate today's briefing. Read from Done/, Plans/, Needs_Action/, Pending_Approval/, and Logs/actions.log. Save output to Plans/briefing_$(Get-Date -Format 'yyyyMMdd').md and log BRIEFING entry to actions.log.`""
$WeeklyArgs = "--print `"Use the weekly_summarizer skill in Mode 2 (Weekly Summary) to generate this week's summary. Aggregate 7 days of activity from Done/, Logs/actions.log. Compare trends to previous weekly summary if available. Save output to Plans/weekly_summary_$(Get-Date -Format 'yyyyMMdd').md and log BRIEFING entry to actions.log.`""

function Show-Config {
    Write-Host ""
    Write-Host "Schedule Configuration:" -ForegroundColor Cyan
    Write-Host "  Daily Briefing: $($Config.DailyBriefingTime) every day" -ForegroundColor White
    Write-Host "  Weekly Summary: $($Config.WeeklySummaryTime) every $($Config.WeeklySummaryDay)" -ForegroundColor White
    Write-Host "  Timezone: $($Config.Timezone)" -ForegroundColor White
    Write-Host "  Project: $ProjectRoot" -ForegroundColor White
    Write-Host ""
}

function Remove-ScheduledTasks {
    Write-Host "Removing scheduled tasks..." -ForegroundColor Yellow
    $removed = 0
    foreach ($name in @($DailyTaskName, $WeeklyTaskName)) {
        $existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
        if ($existing) {
            Unregister-ScheduledTask -TaskName $name -Confirm:$false
            Write-Host "  Removed: $name" -ForegroundColor Green
            $removed++
        } else {
            Write-Host "  Not found: $name" -ForegroundColor Gray
        }
    }
    if ($removed -gt 0) {
        Write-Host "Removed $removed scheduled task(s)." -ForegroundColor Green
    } else {
        Write-Host "No tasks to remove." -ForegroundColor Yellow
    }
}

function List-ScheduledTasks {
    Write-Host "Silver Tier Scheduled Tasks:" -ForegroundColor Cyan
    Write-Host ""
    foreach ($name in @($DailyTaskName, $WeeklyTaskName)) {
        $task = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
        if ($task) {
            $info = Get-ScheduledTaskInfo -TaskName $name -ErrorAction SilentlyContinue
            Write-Host "  $name" -ForegroundColor Green
            Write-Host "    State: $($task.State)"
            Write-Host "    Last Run: $($info.LastRunTime)"
            Write-Host "    Next Run: $($info.NextRunTime)"
            Write-Host ""
        } else {
            Write-Host "  $name - NOT REGISTERED" -ForegroundColor Yellow
            Write-Host ""
        }
    }
}

function Register-ScheduledTasks {
    Show-Config

    if ($DryRun) {
        Write-Host "[DRY RUN] Would create the following scheduled tasks:" -ForegroundColor Cyan
        Write-Host ""
        Write-Host "  1. $DailyTaskName" -ForegroundColor White
        Write-Host "     Trigger: Daily at $($Config.DailyBriefingTime)" -ForegroundColor Gray
        Write-Host "     Action: claude --print (daily briefing)" -ForegroundColor Gray
        Write-Host ""
        Write-Host "  2. $WeeklyTaskName" -ForegroundColor White
        Write-Host "     Trigger: $($Config.WeeklySummaryDay) at $($Config.WeeklySummaryTime)" -ForegroundColor Gray
        Write-Host "     Action: claude --print (weekly summary)" -ForegroundColor Gray
        return
    }

    # Check for admin privileges
    $isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $isAdmin) {
        Write-Host "WARNING: Not running as Administrator. Task creation may fail." -ForegroundColor Yellow
        Write-Host "Run PowerShell as Administrator for best results." -ForegroundColor Yellow
        Write-Host ""
    }

    # --- Daily Briefing Task ---
    Write-Host "Creating daily briefing task..." -ForegroundColor Cyan

    # Remove existing if present
    $existing = Get-ScheduledTask -TaskName $DailyTaskName -ErrorAction SilentlyContinue
    if ($existing) {
        Unregister-ScheduledTask -TaskName $DailyTaskName -Confirm:$false
        Write-Host "  Removed existing task." -ForegroundColor Gray
    }

    $dailyTrigger = New-ScheduledTaskTrigger -Daily -At "$($Config.DailyBriefingTime)"
    $dailyAction = New-ScheduledTaskAction `
        -Execute $ClaudeCmd `
        -Argument "--print `"Use the weekly_summarizer skill in Mode 1 (Daily Briefing) to generate today's briefing.`"" `
        -WorkingDirectory $ProjectRoot

    $dailySettings = New-ScheduledTaskSettingsSet `
        -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries `
        -StartWhenAvailable `
        -ExecutionTimeLimit (New-TimeSpan -Minutes 5)

    try {
        Register-ScheduledTask `
            -TaskName $DailyTaskName `
            -Trigger $dailyTrigger `
            -Action $dailyAction `
            -Settings $dailySettings `
            -Description "Silver Tier: Generate daily morning briefing via Claude Code weekly_summarizer skill" `
            | Out-Null
        Write-Host "  Created: $DailyTaskName (daily at $($Config.DailyBriefingTime))" -ForegroundColor Green
    }
    catch {
        Write-Host "  FAILED to create $DailyTaskName : $_" -ForegroundColor Red
    }

    # --- Weekly Summary Task ---
    Write-Host "Creating weekly summary task..." -ForegroundColor Cyan

    $existing = Get-ScheduledTask -TaskName $WeeklyTaskName -ErrorAction SilentlyContinue
    if ($existing) {
        Unregister-ScheduledTask -TaskName $WeeklyTaskName -Confirm:$false
        Write-Host "  Removed existing task." -ForegroundColor Gray
    }

    $weeklyTrigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $Config.WeeklySummaryDay -At "$($Config.WeeklySummaryTime)"
    $weeklyAction = New-ScheduledTaskAction `
        -Execute $ClaudeCmd `
        -Argument "--print `"Use the weekly_summarizer skill in Mode 2 (Weekly Summary) to generate this week's summary.`"" `
        -WorkingDirectory $ProjectRoot

    $weeklySettings = New-ScheduledTaskSettingsSet `
        -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries `
        -StartWhenAvailable `
        -ExecutionTimeLimit (New-TimeSpan -Minutes 10)

    try {
        Register-ScheduledTask `
            -TaskName $WeeklyTaskName `
            -Trigger $weeklyTrigger `
            -Action $weeklyAction `
            -Settings $weeklySettings `
            -Description "Silver Tier: Generate weekly activity summary via Claude Code weekly_summarizer skill" `
            | Out-Null
        Write-Host "  Created: $WeeklyTaskName ($($Config.WeeklySummaryDay) at $($Config.WeeklySummaryTime))" -ForegroundColor Green
    }
    catch {
        Write-Host "  FAILED to create $WeeklyTaskName : $_" -ForegroundColor Red
    }

    Write-Host ""
    Write-Host "Setup complete. Use -List to verify, -Remove to unregister." -ForegroundColor Cyan
}

# Main execution
Write-Host ""
Write-Host "Silver Tier - Schedule Setup" -ForegroundColor Blue
Write-Host "============================" -ForegroundColor Blue

if ($Remove) {
    Remove-ScheduledTasks
}
elseif ($List) {
    List-ScheduledTasks
}
else {
    Register-ScheduledTasks
}
