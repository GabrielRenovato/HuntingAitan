$ErrorActionPreference='Stop'
$root=(Split-Path -Parent $PSScriptRoot)
$principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Start-Process powershell.exe -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath) -Verb RunAs -WindowStyle Hidden
    exit 0
}
& (Join-Path $root '.venv\Scripts\python.exe') (Join-Path $root 'tools\observar_autoataque_alfeim.py')
