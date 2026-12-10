param([switch]$Executar)
$ErrorActionPreference='Stop'
$root=(Split-Path -Parent $PSScriptRoot)
$errorFile=Join-Path $root 'build\calibracao_autoataque_alfeim\erro_admin.txt'
trap { $_ | Out-String | Set-Content -LiteralPath $errorFile; exit 1 }
$principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    $extra=if($Executar){' -Executar'}else{''}
    Start-Process powershell.exe -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}"{1}' -f $PSCommandPath,$extra) -Verb RunAs -WindowStyle Hidden
    exit 0
}
if ($Executar) {
    $profilePath=Join-Path $env:APPDATA 'HuntingAitan-alfeim'
    $all=@(Get-CimInstance Win32_Process)
    $titles=@(Get-Process | Where-Object {$_.ProcessName -in @('electron','HuntingAitan') -and $_.MainWindowTitle -eq 'alfeim'} | Select-Object -ExpandProperty Id)
    $panels=@($all | Where-Object {$_.Name -in @('electron.exe','HuntingAitan.exe') -and
        (($_.CommandLine -and $_.CommandLine.Contains($profilePath) -and $_.CommandLine -notmatch '--type=') -or $_.ProcessId -in $titles)})
    foreach($panel in $panels) {
        $motors=@($all | Where-Object {$_.ParentProcessId -eq $panel.ProcessId -and $_.CommandLine -match 'hunt_bridge\.py"?\s+run\s'})
        $process=Get-Process -Id $panel.ProcessId -ErrorAction SilentlyContinue
        if($process -and -not $process.CloseMainWindow()){throw 'Painel do Alfeim não aceitou parada'}
        $deadline=(Get-Date).AddSeconds(30)
        do {
            Start-Sleep -Milliseconds 200
            $remaining=@($motors | Where-Object {Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue})
            $remainingPanel=Get-Process -Id $panel.ProcessId -ErrorAction SilentlyContinue
        } while(($remaining.Count -gt 0 -or $remainingPanel) -and (Get-Date) -lt $deadline)
        if($remaining.Count -gt 0 -or $remainingPanel){throw 'Motor do Alfeim ainda ativo; teste cancelado'}
    }
}
$arguments=@((Join-Path $root 'tools\calibrar_autoataque_alfeim.py'))
if($Executar){$arguments+='--execute'}
& (Join-Path $root '.venv\Scripts\python.exe') @arguments
if($LASTEXITCODE -ne 0){throw 'Ferramenta de calibração encerrou com erro'}
