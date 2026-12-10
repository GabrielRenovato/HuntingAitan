param([switch]$Butos,[switch]$PenzaLeste,[switch]$Resume,[switch]$RepetirMina)
$ErrorActionPreference = 'Stop'
if(($Butos -and $PenzaLeste) -or ($RepetirMina -and ($Butos -or $PenzaLeste))){throw 'Selecione somente um circuito para a reabertura.'}
trap { $_ | Out-String | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\restart_swethc_error.txt'); exit 1 }
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    $extra = if ($Butos) { ' -Butos' } else { '' }
    if($PenzaLeste){$extra+=' -PenzaLeste'}
    if($Resume){$extra+=' -Resume'}
    if($RepetirMina){$extra+=' -RepetirMina'}
    Start-Process powershell.exe -ArgumentList (('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath)+$extra) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$huntingRoot = (Split-Path -Parent $PSScriptRoot)
$huntingProfile = Join-Path $env:APPDATA 'HuntingAitan-SweThc'
$allHuntingProcesses = Get-CimInstance Win32_Process
$selectedPanels = @($allHuntingProcesses | Where-Object {
    $_.Name -eq 'electron.exe' -and $_.CommandLine -and
    $_.CommandLine.Contains($huntingProfile) -and $_.CommandLine.Contains('aika_hunt_app') -and
    $_.CommandLine -notmatch '--type='
})
foreach ($selectedPanel in $selectedPanels) {
    $activeMotor = @($allHuntingProcesses | Where-Object {
        $_.ParentProcessId -eq $selectedPanel.ProcessId -and $_.CommandLine -match 'hunt_bridge\.py"?\s+run\s'
    })
    if ($activeMotor.Count -gt 0) {
        # WM_CLOSE passa pelo handler do Electron, que envia stop ao motor.
        $panelProcess = Get-Process -Id $selectedPanel.ProcessId -ErrorAction Stop
        if (-not $panelProcess.CloseMainWindow()) { throw 'O painel nao aceitou a parada para reiniciar.' }
        $stopDeadline = (Get-Date).AddSeconds(30)
        do {
            Start-Sleep -Milliseconds 200
            $remainingMotors = @($activeMotor | Where-Object { Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue })
        } while ($remainingMotors.Count -gt 0 -and (Get-Date) -lt $stopDeadline)
        if ($remainingMotors.Count -gt 0) { throw 'O motor ainda esta encerrando; reinicio suspenso.' }
    }
    if (Get-Process -Id $selectedPanel.ProcessId -ErrorAction SilentlyContinue) { Stop-Process -Id $selectedPanel.ProcessId -Force }
}
$env:AIKA_PYTHON = Join-Path $huntingRoot '.venv\Scripts\python.exe'
& $env:AIKA_PYTHON (Join-Path $huntingRoot 'tools\vincular_swethc.py')
if ($LASTEXITCODE -ne 0) { throw 'Nao foi possivel identificar um unico SweThc conectado; perfil preservado.' }
if ($Butos) {
    & $env:AIKA_PYTHON (Join-Path $huntingRoot 'tools\configurar_butos_swethc.py')
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível selecionar a rota dos Butos no SweThc.' }
}
if($PenzaLeste){
    & $env:AIKA_PYTHON (Join-Path $huntingRoot 'tools\configurar_penza_leste_swethc.py')
    if($LASTEXITCODE -ne 0){throw 'Não foi possível selecionar o novo circuito Penza no SweThc.'}
}
if($RepetirMina){
    & $env:AIKA_PYTHON (Join-Path $huntingRoot 'tools\ativar_repeticao_mina_swethc.py')
    if($LASTEXITCODE -ne 0){throw 'Nao foi possivel habilitar a repeticao da Mina no SweThc.'}
}
$electron = Join-Path $huntingRoot 'node_modules\electron\dist\electron.exe'
$ui = Join-Path $huntingRoot 'aika_hunt_app'
. (Join-Path $PSScriptRoot 'process_elevation.ps1')
$resumeArgument=if($Resume){' --resume-hunt'}else{''}
$startedPanel = Start-Process $electron -ArgumentList (('"{0}" --user-data-dir="{1}"' -f $ui, $huntingProfile)+$resumeArgument) -WorkingDirectory $huntingRoot -Verb RunAs -WindowStyle Normal -PassThru
$elevated=[HuntingElevationProof]::IsElevated($startedPanel.Id)
if(-not $elevated){throw 'O Hunting do SweThc iniciou sem administrador.'}
$receipt = Join-Path $PSScriptRoot 'hunt_data\restarted_swethc.json'
@{pid=$startedPanel.Id;profile=$huntingProfile;source=$huntingRoot;hunt_started=$false;resume_requested=[bool]$Resume;repetir_mina=[bool]$RepetirMina;elevated=$elevated;opened_at=(Get-Date).ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
