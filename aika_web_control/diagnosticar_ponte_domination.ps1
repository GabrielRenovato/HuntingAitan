$ErrorActionPreference='Stop'
$destino=Join-Path $PSScriptRoot 'hunt_data\diagnostico_ponte_domination.json'
trap { $_ | Out-String | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\diagnostico_ponte_domination_error.txt'); exit 1 }
$principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if(-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Start-Process powershell.exe -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$raiz=(Split-Path -Parent $PSScriptRoot)
& (Join-Path $raiz '.venv\Scripts\python.exe') (Join-Path $raiz 'tools\diagnosticar_ponte_domination.py') $destino
if($LASTEXITCODE -ne 0){throw 'Diagnóstico da ponte não concluiu.'}
