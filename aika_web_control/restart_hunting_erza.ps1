param([switch]$Resume)
$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    $resumeArgument=if($Resume){' -Resume'}else{''}
    Start-Process powershell.exe -ArgumentList (('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath)+$resumeArgument) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$huntingRoot = (Split-Path -Parent $PSScriptRoot)
$huntingProfile = Join-Path $env:APPDATA 'HuntingAitan-ErzaSama'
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
        $panelProcess=Get-Process -Id $selectedPanel.ProcessId -ErrorAction Stop
        if(-not $panelProcess.CloseMainWindow()){throw 'O painel da ErzaSama nao aceitou a parada cooperativa.'}
        $stopDeadline=(Get-Date).AddSeconds(30)
        do {
            Start-Sleep -Milliseconds 200
            $remaining=@($activeMotor | Where-Object {Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue})
        } while($remaining.Count -gt 0 -and (Get-Date) -lt $stopDeadline)
        if($remaining.Count -gt 0){throw 'O motor da ErzaSama ainda esta encerrando; reinicio suspenso.'}
    }
    if(Get-Process -Id $selectedPanel.ProcessId -ErrorAction SilentlyContinue){Stop-Process -Id $selectedPanel.ProcessId -Force}
}
$env:AIKA_PYTHON = Join-Path $huntingRoot '.venv\Scripts\python.exe'
$electron = Join-Path $huntingRoot 'node_modules\electron\dist\electron.exe'
$ui = Join-Path $huntingRoot 'aika_hunt_app'
$resumeArgument=if($Resume){' --resume-hunt'}else{''}
$startedPanel = Start-Process $electron -ArgumentList (('"{0}" --user-data-dir="{1}"' -f $ui, $huntingProfile)+$resumeArgument) -WorkingDirectory $huntingRoot -WindowStyle Normal -PassThru
$receipt = Join-Path $PSScriptRoot 'hunt_data\restarted_erza.json'
@{pid=$startedPanel.Id;profile=$huntingProfile;source=$huntingRoot;hunt_started=$false;resume_requested=[bool]$Resume;opened_at=(Get-Date).ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
