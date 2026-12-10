$ErrorActionPreference='Stop'
$root=(Split-Path -Parent $PSScriptRoot)
$log=Join-Path $root 'build\inspecao_menus_jardim_admin.log'
try {
    $principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Start-Process powershell.exe -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath) -Verb RunAs -WindowStyle Hidden
        exit 0
    }
    Set-Location -LiteralPath $root
    & (Join-Path $root '.venv\Scripts\python.exe') (Join-Path $root 'tools\inspecionar_menus_jardim.py') *> $log
    if ($LASTEXITCODE -ne 0) { throw ('Diagnóstico Python encerrou com código '+$LASTEXITCODE) }
} catch { $_ | Out-String | Add-Content -LiteralPath $log; exit 1 }
