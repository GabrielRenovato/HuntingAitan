$ErrorActionPreference='Stop'
$root=(Split-Path -Parent $PSScriptRoot)
$errorFile=Join-Path $root 'build\prova_entrada_domination_admin_error.txt'
trap { $_ | Out-String | Set-Content -LiteralPath $errorFile; exit 1 }
$principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Start-Process powershell.exe -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$profilePath=Join-Path $env:APPDATA 'HuntingAitan-Domination'
$all=@(Get-CimInstance Win32_Process)
$titles=@(Get-Process | Where-Object {$_.ProcessName -in @('electron','HuntingAitan') -and $_.MainWindowTitle -eq 'Domination'} | Select-Object -ExpandProperty Id)
$panels=@($all | Where-Object {$_.Name -in @('electron.exe','HuntingAitan.exe') -and
    (($_.CommandLine -and $_.CommandLine.Contains($profilePath) -and $_.CommandLine -notmatch '--type=') -or $_.ProcessId -in $titles)})
foreach($panel in $panels) {
    $motors=@($all | Where-Object {$_.ParentProcessId -eq $panel.ProcessId -and $_.CommandLine -match 'hunt_bridge\.py"?\s+run\s'})
    $process=Get-Process -Id $panel.ProcessId -ErrorAction SilentlyContinue
    if($process -and -not $process.CloseMainWindow()){throw 'Painel do Domination não aceitou parada'}
    $deadline=(Get-Date).AddSeconds(30)
    do {
        Start-Sleep -Milliseconds 200
        $remaining=@($motors | Where-Object {Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue})
        $remainingPanel=Get-Process -Id $panel.ProcessId -ErrorAction SilentlyContinue
    } while(($remaining.Count -gt 0 -or $remainingPanel) -and (Get-Date) -lt $deadline)
    if($remaining.Count -gt 0 -or $remainingPanel){throw 'Motor ainda encerrando; teste cancelado'}
}
try {
    & (Join-Path $root '.venv\Scripts\python.exe') (Join-Path $root 'tools\provar_entrada_domination.py')
} finally {
    & (Join-Path $PSScriptRoot 'open_domination.ps1')
}
