param([ValidatePattern('^[A-Za-z0-9_-]{1,40}$')][string]$Character)
$ErrorActionPreference='Stop'
$taskReceipt=Join-Path $PSScriptRoot ('hunt_data\opened_'+$Character.ToLowerInvariant()+'.json')
trap { $_ | Out-String | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\open_character_error.txt'); exit 1 }
$taskPrincipal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if(-not $taskPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){
    Start-Process powershell.exe -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" -Character "{1}"' -f $PSCommandPath,$Character) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$taskRoot=(Split-Path -Parent $PSScriptRoot)
$env:AIKA_PYTHON=Join-Path $taskRoot '.venv\Scripts\python.exe'
& $env:AIKA_PYTHON (Join-Path $taskRoot 'tools\preparar_perfil_personagem.py') --name $Character
if($LASTEXITCODE -ne 0){throw 'Nao foi possivel identificar o personagem; nenhum Hunting novo foi iniciado.'}
$taskBinding=Get-Content -Raw -LiteralPath (Join-Path $taskRoot ('build\vinculo_'+$Character.ToLowerInvariant()+'.json')) | ConvertFrom-Json
$taskElectron=Join-Path $taskRoot 'node_modules\electron\dist\electron.exe'
$taskUi=Join-Path $taskRoot 'aika_hunt_app'
$taskPanel=Start-Process $taskElectron -ArgumentList ('"{0}" --user-data-dir="{1}"' -f $taskUi,$taskBinding.profile) -WorkingDirectory $taskRoot -WindowStyle Normal -PassThru
. (Join-Path $PSScriptRoot 'process_elevation.ps1')
if(-not [HuntingElevationProof]::IsElevated($taskPanel.Id)){throw 'Painel sem administrador; abertura nao confirmada.'}
@{name=$taskBinding.name;pid=$taskPanel.Id;elevated=$true;client_pid=$taskBinding.client_pid;client_hwnd=$taskBinding.client_hwnd;profile=$taskBinding.profile;created=$taskBinding.created;hunt_started=$false;opened_at=(Get-Date).ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath $taskReceipt -Encoding UTF8
