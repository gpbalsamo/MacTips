$ErrorActionPreference = 'Stop'
$name   = 'Start RTXG WSL Server'
$user   = "$env:COMPUTERNAME\$env:USERNAME"
$action = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\wsl.exe" -Argument '-d RTXG-Linux -u pad --exec /bin/true'
$boot   = New-ScheduledTaskTrigger -AtStartup;           $boot.Delay  = 'PT45S'
$logon  = New-ScheduledTaskTrigger -AtLogOn -User $user; $logon.Delay = 'PT20S'
$set    = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
            -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
# S4U: runs at boot without anyone logged on and without storing a password.
$pr     = New-ScheduledTaskPrincipal -UserId $user -LogonType S4U -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger @($boot,$logon) -Settings $set -Principal $pr `
  -Description 'Start the RTXG-Linux WSL distro (sshd :2222, tailscaled = tailnet node "rtxg") after boot/logon. Managed from MacTips docs.' -Force | Out-Null
$t = Get-ScheduledTask -TaskName $name
"user=$($t.Principal.UserId) logon=$($t.Principal.LogonType) args=$($t.Actions[0].Arguments) triggers=$(($t.Triggers|%{$_.CimClass.CimClassName}) -join ',')"
Start-ScheduledTask -TaskName $name; Start-Sleep 15
$i = Get-ScheduledTaskInfo -TaskName $name; "lastRun=$($i.LastRunTime) result=$($i.LastTaskResult)"
