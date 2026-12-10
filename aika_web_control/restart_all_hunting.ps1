$ErrorActionPreference='Stop'
$receipt=Join-Path $PSScriptRoot 'hunt_data\restarted_all_hunting.json'
$errorFile=Join-Path $PSScriptRoot 'hunt_data\restart_all_hunting_error.txt'
trap { $_ | Out-String | Set-Content -LiteralPath $errorFile; exit 1 }
$principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Start-Process powershell.exe -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$root=(Split-Path -Parent $PSScriptRoot)
$characters=@('Domination','SweThc','ErzaSama','alfeim')
$env:AIKA_PYTHON=Join-Path $root '.venv\Scripts\python.exe'
$electron=Join-Path $root 'node_modules\electron\dist\electron.exe'
$ui=Join-Path $root 'aika_hunt_app'
. (Join-Path $PSScriptRoot 'process_elevation.ps1')
$processes=@(Get-CimInstance Win32_Process)
$selected=@()
foreach($character in $characters) {
    $profilePath=Join-Path $env:APPDATA ('HuntingAitan-'+$character)
    if (-not (Test-Path -LiteralPath (Join-Path $profilePath 'profile.json'))) { throw ('Perfil ausente: '+$character) }
    $titles=@(Get-Process | Where-Object {$_.ProcessName -in @('electron','HuntingAitan') -and $_.MainWindowTitle -eq $character} | Select-Object -ExpandProperty Id)
    $panels=@($processes | Where-Object {$_.Name -in @('electron.exe','HuntingAitan.exe') -and
        (($_.CommandLine -and $_.CommandLine.Contains($profilePath) -and $_.CommandLine -notmatch '--type=') -or $_.ProcessId -in $titles)})
    foreach($panel in $panels) {
        $motors=@($processes | Where-Object {$_.ParentProcessId -eq $panel.ProcessId -and
            ($_.CommandLine -match 'hunt_bridge\.py"?\s+run\s' -or $_.Name -eq 'hunt_backend.exe')})
        $selected+=@{character=$character;panel=$panel.ProcessId;motors=@($motors.ProcessId)}
    }
}
# Fecha todos antes de reabrir o primeiro; WM_CLOSE passa pelo stop cooperativo.
foreach($item in $selected) {
    $p=Get-Process -Id $item.panel -ErrorAction SilentlyContinue
    if($p -and -not $p.CloseMainWindow()) {throw ('Painel não aceitou a parada: '+$item.character)}
}
$deadline=(Get-Date).AddSeconds(35)
do {
    $remaining=@()
    foreach($item in $selected) {
        foreach($huntingProcessId in (@($item.panel)+$item.motors | Where-Object {$_ -and [int]$_ -gt 0})) {
            if(Get-Process -Id $huntingProcessId -ErrorAction SilentlyContinue) {$remaining+=$huntingProcessId}
        }
    }
    if($remaining.Count -gt 0){Start-Sleep -Milliseconds 200}
} while($remaining.Count -gt 0 -and (Get-Date) -lt $deadline)
if($remaining.Count -gt 0){throw ('Encerramento ainda pendente, nenhuma instância nova criada. PIDs: '+($remaining -join ', '))}
$opened=@()
foreach($character in $characters) {
    $profilePath=Join-Path $env:APPDATA ('HuntingAitan-'+$character)
    $newPanel=Start-Process $electron -ArgumentList ('"{0}" --user-data-dir="{1}"' -f $ui,$profilePath) -WorkingDirectory $root -Verb RunAs -WindowStyle Normal -PassThru
    $elevated=[HuntingElevationProof]::IsElevated($newPanel.Id)
    if(-not $elevated){throw ('Painel sem elevação: '+$character)}
    $opened+=@{name=$character;pid=$newPanel.Id;profile=$profilePath;source=$root;hunt_started=$false;elevated=$elevated;opened_at=(Get-Date).ToString('o')}
    $opened | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
}
