param([switch]$Resume)
$ErrorActionPreference = 'Stop'
trap { $_ | Out-String | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\open_alfeim_error.txt'); exit 1 }
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    $resumeArgument=if($Resume){' -Resume'}else{''}
    Start-Process powershell.exe -ArgumentList (('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath)+$resumeArgument) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$huntingRoot = (Split-Path -Parent $PSScriptRoot)
$env:AIKA_PYTHON = Join-Path $huntingRoot '.venv\Scripts\python.exe'
$electron = Join-Path $huntingRoot 'node_modules\electron\dist\electron.exe'
$ui = Join-Path $huntingRoot 'aika_hunt_app'
& $env:AIKA_PYTHON (Join-Path $huntingRoot 'tools/vincular_alfeim.py')
if ($LASTEXITCODE -ne 0) { throw 'Falha ao validar o perfil do Alfeim.' }
$opened = @()
foreach ($character in @('alfeim')) {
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
        if ($active.Count -gt 0) {
            $panelProcess = Get-Process -Id $panel.ProcessId -ErrorAction Stop
            if (-not $panelProcess.CloseMainWindow()) { throw 'O painel do Alfeim nao aceitou a parada.' }
            $stopDeadline = (Get-Date).AddSeconds(12)
            do {
                Start-Sleep -Milliseconds 200
                $remainingMotors = @($active | Where-Object { Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue })
            } while ($remainingMotors.Count -gt 0 -and (Get-Date) -lt $stopDeadline)
            if ($remainingMotors.Count -gt 0) { throw 'O motor do Alfeim ainda esta encerrando; reinicio suspenso.' }
        }
        if (Get-Process -Id $panel.ProcessId -ErrorAction SilentlyContinue) { Stop-Process -Id $panel.ProcessId -Force }
    }
    $resumeArgument=if($Resume){' --resume-hunt'}else{''}
    $newPanel = Start-Process $electron -ArgumentList (('"{0}" --user-data-dir="{1}"' -f $ui,$profilePath)+$resumeArgument) -WorkingDirectory $huntingRoot -WindowStyle Normal -PassThru
    $opened += @{name=$character;pid=$newPanel.Id;profile=$profilePath;hunt_started=$false;source=$huntingRoot;resume_requested=[bool]$Resume;opened_at=(Get-Date).ToString('o')}
}
$opened | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\opened_alfeim.json') -Encoding UTF8
