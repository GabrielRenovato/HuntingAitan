param([switch]$Restart)
$ErrorActionPreference='Stop'
$taskFolder=Join-Path $env:LOCALAPPDATA 'AikaMultiview'
New-Item -ItemType Directory -Path $taskFolder -Force | Out-Null
trap { $_ | Out-String | Set-Content -LiteralPath (Join-Path $taskFolder 'start_error.txt'); exit 1 }
$taskPrincipal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if(-not $taskPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){
    $taskExtra=if($Restart){' -Restart'}else{''}
    Start-Process powershell.exe -ArgumentList (('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath)+$taskExtra) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$taskScript=Join-Path $PSScriptRoot 'aika_multiview.py'
$taskStatus=$null
try{$taskStatus=Get-Content -Raw -LiteralPath (Join-Path $taskFolder 'status.json') | ConvertFrom-Json}catch{}
$taskExisting=@(Get-CimInstance Win32_Process | Where-Object {
    $_.Name -in @('python.exe','pythonw.exe') -and $_.CommandLine -and
    ($_.CommandLine.Contains($taskScript) -or
     ($taskStatus -and $_.ProcessId -eq $taskStatus.pid -and $_.CommandLine -match 'aika_multiview\.py' -and (Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue).MainWindowTitle -like '*quatro contas*'))
})
if($taskExisting.Count -and -not $Restart){exit 0}
foreach($taskProcess in $taskExisting){Stop-Process -Id $taskProcess.ProcessId -Force -ErrorAction SilentlyContinue}
$taskPython=Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
if(-not (Test-Path -LiteralPath $taskPython)){throw 'Python do mosaico não encontrado.'}
$taskViewMode=if($taskStatus -and $taskStatus.fullscreen){' --fullscreen'}else{''}
$taskStarted=Start-Process $taskPython -ArgumentList (('"{0}" --maximized' -f $taskScript)+$taskViewMode) -WorkingDirectory $PSScriptRoot -WindowStyle Normal -RedirectStandardOutput (Join-Path $taskFolder 'stdout.log') -RedirectStandardError (Join-Path $taskFolder 'stderr.log') -PassThru
@{pid=$taskStarted.Id;elevated=$true;requested_at=(Get-Date).ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskFolder 'launch.json') -Encoding UTF8
