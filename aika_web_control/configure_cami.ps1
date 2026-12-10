$ErrorActionPreference='Stop'
trap { $_ | Out-String | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\configure_cami_error.txt'); exit 1 }
$taskPrincipal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if(-not $taskPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){
    Start-Process powershell.exe -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$taskRoot=(Split-Path -Parent $PSScriptRoot)
$taskProfile=Join-Path $env:APPDATA 'HuntingAitan-camibernardes'
$taskProcesses=@(Get-CimInstance Win32_Process)
$taskPanels=@($taskProcesses | Where-Object {$_.Name -eq 'electron.exe' -and $_.CommandLine -and $_.CommandLine.Contains($taskProfile) -and $_.CommandLine -notmatch '--type='})
$taskWasRunning=$false
foreach($taskPanel in $taskPanels){
    $taskMotors=@($taskProcesses | Where-Object {$_.ParentProcessId -eq $taskPanel.ProcessId -and $_.CommandLine -match 'hunt_bridge\.py"?\s+run\s'})
    if($taskMotors.Count -gt 0){$taskWasRunning=$true}
    $taskLive=Get-Process -Id $taskPanel.ProcessId -ErrorAction Stop
    if(-not $taskLive.CloseMainWindow()){throw 'Painel da Cami não aceitou o fechamento para configurar.'}
    $taskDeadline=(Get-Date).AddSeconds(30)
    do{Start-Sleep -Milliseconds 200;$taskRemaining=@($taskMotors | Where-Object {Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue})}while($taskRemaining.Count -gt 0 -and (Get-Date) -lt $taskDeadline)
    if($taskRemaining.Count){throw 'Motor ainda encerrando; ajuste suspenso.'}
    $taskPanelDeadline=(Get-Date).AddSeconds(8)
    while((Get-Process -Id $taskPanel.ProcessId -ErrorAction SilentlyContinue) -and (Get-Date) -lt $taskPanelDeadline){Start-Sleep -Milliseconds 200}
    if(Get-Process -Id $taskPanel.ProcessId -ErrorAction SilentlyContinue){throw 'O painel ainda está salvando; ajuste suspenso.'}
}
$taskFolder=Join-Path $taskRoot ('build\config_cami_'+(Get-Date -Format 'yyyyMMdd_HHmmss'))
New-Item -ItemType Directory -Path $taskFolder -Force | Out-Null
@{folder=$taskFolder;started_at=(Get-Date).ToString('o');resume_requested=$taskWasRunning} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\config_cami_session.json') -Encoding UTF8
if($taskWasRunning){
    & (Join-Path $taskRoot '.venv\Scripts\python.exe') (Join-Path $taskRoot 'tools\configurar_cami_por_barra.py') $taskFolder --resume
}else{
    & (Join-Path $taskRoot '.venv\Scripts\python.exe') (Join-Path $taskRoot 'tools\configurar_cami_por_barra.py') $taskFolder
}
