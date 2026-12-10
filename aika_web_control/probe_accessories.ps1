param([Parameter(Mandatory=$true)][string]$OutputPath)
$ErrorActionPreference='Stop'
$principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if(-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Start-Process powershell.exe -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" -OutputPath "{1}"' -f $PSCommandPath,$OutputPath) -Verb RunAs -WindowStyle Hidden
    exit 0
}
& (Join-Path $PSScriptRoot '.venv\Scripts\python.exe') (Join-Path $PSScriptRoot 'probe_accessories.py') --output $OutputPath
if($LASTEXITCODE -ne 0){throw 'A leitura dos acessórios não foi concluída.'}
