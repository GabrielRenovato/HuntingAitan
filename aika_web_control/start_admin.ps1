$ErrorActionPreference = 'Stop'
$controlDir = $PSScriptRoot
$controlPython = Join-Path $controlDir '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $controlPython)) {
    $controlPython = (Get-Command python -ErrorAction Stop).Source
}
$controlServer = Join-Path $controlDir 'server.py'
try {
    $controlIdentity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $controlPrincipal = New-Object Security.Principal.WindowsPrincipal($controlIdentity)
    if (-not $controlPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Start-Process -FilePath 'powershell.exe' -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath) -Verb RunAs -WindowStyle Hidden
        exit 0
    }
    $controlListeners = Get-NetTCPConnection -LocalPort 7890 -State Listen -ErrorAction SilentlyContinue
    foreach ($controlPid in ($controlListeners.OwningProcess | Select-Object -Unique)) {
        if (-not $controlPid) { continue }
        $controlProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$controlPid"
        if ($controlProcess.CommandLine -and $controlProcess.CommandLine.Contains($controlServer)) {
            Stop-Process -Id $controlPid -Force
        } else {
            throw 'A porta 7890 esta ocupada por outro processo. Nenhum processo externo foi encerrado.'
        }
    }
    Start-Process -FilePath $controlPython -ArgumentList ('"{0}"' -f $controlServer) -WorkingDirectory $controlDir -WindowStyle Hidden -RedirectStandardOutput (Join-Path $controlDir 'server.stdout.log') -RedirectStandardError (Join-Path $controlDir 'server.stderr.log')
} catch {
    Write-Error 'Não foi possível iniciar como administrador. Confirme a permissão do Windows e tente novamente.'
    exit 1
}
