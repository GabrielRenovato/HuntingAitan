$ErrorActionPreference = 'Stop'
$controlIdentity = [Security.Principal.WindowsIdentity]::GetCurrent()
$controlPrincipal = New-Object Security.Principal.WindowsPrincipal($controlIdentity)
if (-not $controlPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Start-Process -FilePath 'powershell.exe' -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$huntingRoot = $env:HUNTING_AITAN_ROOT
if (-not $huntingRoot) {
    $huntingRoot = (Split-Path -Parent $PSScriptRoot)
}
$huntingElectron = Join-Path $huntingRoot 'node_modules\electron\dist\electron.exe'
$huntingUi = Join-Path $huntingRoot 'aika_hunt_app'
$env:AIKA_PYTHON = Join-Path $huntingRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $huntingElectron) -or -not (Test-Path -LiteralPath $env:AIKA_PYTHON)) {
    throw 'Runtime atualizado do HuntingAitan nao encontrado.'
}
$huntingOpened = @()
foreach ($huntingName in @('SweThc', 'Domination')) {
    $huntingProfile = Join-Path $env:APPDATA ('HuntingAitan-' + $huntingName)
    if (-not (Test-Path -LiteralPath (Join-Path $huntingProfile 'profile.json'))) {
        throw ('Perfil especifico ausente: ' + $huntingName)
    }
    $huntingProcess = Start-Process -FilePath $huntingElectron -ArgumentList ('"{0}" --user-data-dir="{1}"' -f $huntingUi, $huntingProfile) -WorkingDirectory $huntingRoot -WindowStyle Normal -PassThru
    $huntingOpened += @{name=$huntingName; pid=$huntingProcess.Id; profile=$huntingProfile; source=$huntingRoot}
}
$huntingReceipt = Join-Path $PSScriptRoot 'hunt_data\opened_desktop.json'
New-Item -ItemType Directory -Path (Split-Path -Parent $huntingReceipt) -Force | Out-Null
$huntingOpened | ConvertTo-Json | Set-Content -LiteralPath $huntingReceipt -Encoding UTF8
