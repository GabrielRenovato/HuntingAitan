$ErrorActionPreference = 'Stop'
$receipt = Join-Path $PSScriptRoot 'hunt_data\restarted_field_profiles.json'
$errorFile = Join-Path $PSScriptRoot 'hunt_data\restart_field_profiles_error.txt'
trap { $_ | Out-String | Set-Content -LiteralPath $errorFile; exit 1 }
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Start-Process powershell.exe -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$huntingRoot = (Split-Path -Parent $PSScriptRoot)
$env:AIKA_PYTHON = Join-Path $huntingRoot '.venv\Scripts\python.exe'
$electron = Join-Path $huntingRoot 'node_modules\electron\dist\electron.exe'
$ui = Join-Path $huntingRoot 'aika_hunt_app'
$opened = @()
foreach ($character in @('alfeim','SweThc','ErzaSama')) {
    $profilePath = Join-Path $env:APPDATA ('HuntingAitan-' + $character)
    $profileFile = Join-Path $profilePath 'profile.json'
    if (-not (Test-Path -LiteralPath $profileFile)) { throw ('Perfil ausente: ' + $character) }
    $processes = @(Get-CimInstance Win32_Process)
    $titleMatches = @(Get-Process | Where-Object { $_.ProcessName -in @('electron','HuntingAitan') -and $_.MainWindowTitle -eq $character } | Select-Object -ExpandProperty Id)
    $panels = @($processes | Where-Object {
        $_.Name -in @('electron.exe','HuntingAitan.exe') -and
        (($_.CommandLine -and $_.CommandLine.Contains($profilePath) -and $_.CommandLine -notmatch '--type=') -or $_.ProcessId -in $titleMatches)
    })
    foreach ($panel in $panels) {
        $motors = @($processes | Where-Object {
            $_.ParentProcessId -eq $panel.ProcessId -and
            ($_.CommandLine -match 'hunt_bridge\.py"?\s+run\s' -or $_.Name -eq 'hunt_backend.exe')
        })
        $panelProcess = Get-Process -Id $panel.ProcessId -ErrorAction SilentlyContinue
        if ($panelProcess -and -not $panelProcess.CloseMainWindow()) { throw ('Painel nao aceitou encerramento: ' + $character) }
        $deadline = (Get-Date).AddSeconds(30)
        do {
            Start-Sleep -Milliseconds 200
            $remainingMotors = @($motors | Where-Object { Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue })
            $remainingPanel = Get-Process -Id $panel.ProcessId -ErrorAction SilentlyContinue
        } while (($remainingMotors.Count -gt 0 -or $remainingPanel) -and (Get-Date) -lt $deadline)
        if ($remainingMotors.Count -gt 0 -or $remainingPanel) { throw ('Encerramento ainda pendente; nova instancia nao iniciada: ' + $character) }
    }
    $newPanel = Start-Process $electron -ArgumentList ('"{0}" --user-data-dir="{1}"' -f $ui,$profilePath) -WorkingDirectory $huntingRoot -WindowStyle Normal -PassThru
    $opened += @{ name=$character; pid=$newPanel.Id; profile=$profilePath; source=$huntingRoot; hunt_started=$false; opened_at=(Get-Date).ToString('o') }
    $opened | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
}
