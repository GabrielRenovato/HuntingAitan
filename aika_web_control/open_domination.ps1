param([switch]$Leopold,[switch]$VeritMisto,[switch]$Resume,[switch]$RetomarRota,[switch]$ServicoJardim)
$ErrorActionPreference = 'Stop'
trap { $_ | Out-String | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\open_domination_error.txt'); exit 1 }
if($Leopold -and $VeritMisto){throw 'Escolha somente um circuito para o Domination.'}
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    $extra=if($Leopold){' -Leopold'}else{''}
    if($VeritMisto){$extra+=' -VeritMisto'}
    if($Resume){$extra+=' -Resume'}
    if($RetomarRota){$extra+=' -RetomarRota'}
    if($ServicoJardim){$extra+=' -ServicoJardim'}
    Start-Process powershell.exe -ArgumentList (('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath)+$extra) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$huntingRoot = (Split-Path -Parent $PSScriptRoot)
$env:AIKA_PYTHON = Join-Path $huntingRoot '.venv\Scripts\python.exe'
if($RetomarRota){$env:AIKA_RESUME_REVIVE='1'}else{Remove-Item Env:AIKA_RESUME_REVIVE -ErrorAction SilentlyContinue}
$electron = Join-Path $huntingRoot 'node_modules\electron\dist\electron.exe'
$ui = Join-Path $huntingRoot 'aika_hunt_app'
. (Join-Path $PSScriptRoot 'process_elevation.ps1')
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
        if ($active.Count -gt 0) {
            $panelProcess = Get-Process -Id $panel.ProcessId -ErrorAction Stop
            if (-not $panelProcess.CloseMainWindow()) { throw 'O painel do Domination nao aceitou a parada.' }
            $stopDeadline = (Get-Date).AddSeconds(30)
            do {
                Start-Sleep -Milliseconds 200
                $remainingMotors = @($active | Where-Object { Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue })
            } while ($remainingMotors.Count -gt 0 -and (Get-Date) -lt $stopDeadline)
            if ($remainingMotors.Count -gt 0) { throw 'O motor do Domination ainda esta encerrando; reinicio suspenso.' }
        }
        if (Get-Process -Id $panel.ProcessId -ErrorAction SilentlyContinue) { Stop-Process -Id $panel.ProcessId -Force }
    }
    if ($Leopold) {
        & $env:AIKA_PYTHON (Join-Path $huntingRoot 'tools\configurar_leopold_domination.py')
        if ($LASTEXITCODE -ne 0) {throw 'Não foi possível selecionar o circuito de Leopold no Domination.'}
    }
    if ($VeritMisto) {
        & $env:AIKA_PYTHON (Join-Path $huntingRoot 'tools\configurar_verit_misto_domination.py')
        if ($LASTEXITCODE -ne 0) {throw 'Não foi possível selecionar o circuito misto no Domination.'}
    }
    if($ServicoJardim){
        & $env:AIKA_PYTHON (Join-Path $huntingRoot 'tools\ativar_servico_jardim_domination.py')
        if($LASTEXITCODE -ne 0){throw 'Nao foi possivel ativar o servico do Jardim do Domination.'}
    }
    $resumeArgument=if($Resume){' --resume-hunt'}else{''}
    $newPanel = Start-Process $electron -ArgumentList (('"{0}" --user-data-dir="{1}"' -f $ui,$profilePath)+$resumeArgument) -WorkingDirectory $huntingRoot -Verb RunAs -WindowStyle Normal -PassThru
    $elevated = [HuntingElevationProof]::IsElevated($newPanel.Id)
    if (-not $elevated) {throw 'O painel iniciou sem elevacao; reabertura nao confirmada.'}
    $opened += @{name=$character;pid=$newPanel.Id;profile=$profilePath;hunt_started=$false;resume_requested=[bool]$Resume;source=$huntingRoot;elevated=$elevated;opened_at=(Get-Date).ToString('o')}
}
$opened | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\opened_domination.json') -Encoding UTF8
