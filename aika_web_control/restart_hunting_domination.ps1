$ErrorActionPreference = 'Stop'
trap { $_ | Out-String | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\restart_domination_error.txt'); exit 1 }
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Start-Process powershell.exe -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$huntingRoot = (Split-Path -Parent $PSScriptRoot)
$env:AIKA_PYTHON = Join-Path $huntingRoot '.venv\Scripts\python.exe'
$electron = Join-Path $huntingRoot 'node_modules\electron\dist\electron.exe'
$ui = Join-Path $huntingRoot 'aika_hunt_app'
$env:AIKA_CLIENT_PID='14764'
$env:AIKA_CLIENT_HWND='20318418'
$probeOutput = & $env:AIKA_PYTHON (Join-Path $huntingRoot 'hunt_bridge.py') 'selftest-capture-isolated'
$probeOutput | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\capture_probe_domination.json') -Encoding UTF8
$probeData = $probeOutput | ConvertFrom-Json
if (-not $probeData.ok) {throw ('Captura do Domination indisponivel: '+$probeOutput)}
$opened = @()
foreach ($character in @('Domination')) {
    $profilePath = Join-Path $env:APPDATA ('HuntingAitan-' + $character)
    if (-not (Test-Path -LiteralPath (Join-Path $profilePath 'profile.json'))) {throw ('Perfil ausente: '+$character)}
    $processes = @(Get-CimInstance Win32_Process)
    $titleMatches = @(Get-Process | Where-Object {$_.ProcessName -in @('electron','HuntingAitan') -and $_.MainWindowTitle -eq $character} | Select-Object -ExpandProperty Id)
    $panels = @($processes | Where-Object {
        $_.Name -in @('electron.exe','HuntingAitan.exe') -and
        (($_.CommandLine -and $_.CommandLine.Contains($profilePath) -and $_.CommandLine -notmatch '--type=') -or $_.ProcessId -in $titleMatches)
    })
    foreach ($panel in $panels) {
        $active = @($processes | Where-Object {$_.ParentProcessId -eq $panel.ProcessId -and ($_.CommandLine -match 'hunt_bridge\.py"?\s+run\s' -or $_.Name -eq 'hunt_backend.exe')})
        foreach ($worker in $active) { Stop-Process -Id $worker.ProcessId -Force }
        Stop-Process -Id $panel.ProcessId -Force
    }
    $newPanel = Start-Process $electron -ArgumentList ('"{0}" --user-data-dir="{1}"' -f $ui,$profilePath) -WorkingDirectory $huntingRoot -WindowStyle Normal -PassThru
    $opened += @{name=$character;pid=$newPanel.Id;profile=$profilePath;hunt_started=$false;source=$huntingRoot}
}
$opened | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\restarted_domination.json') -Encoding UTF8
