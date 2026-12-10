param([switch]$Restart)
$ErrorActionPreference='Stop'
$errorFile=Join-Path $PSScriptRoot 'hunt_data\drops_start_error.txt'
trap { $_ | Out-String | Set-Content -LiteralPath $errorFile; exit 1 }
$principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if(-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    $restartArgument=if($Restart){' -Restart'}else{''}
    Start-Process powershell.exe -ArgumentList (('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath)+$restartArgument) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$script=Join-Path $PSScriptRoot 'drops_server.py'
$data=Join-Path $PSScriptRoot 'hunt_data\drops'
New-Item -ItemType Directory -Path $data -Force | Out-Null
$health=$null
try {$health=Invoke-RestMethod 'http://127.0.0.1:7891/api/health' -TimeoutSec 2} catch {}
if($Restart -and $health -and $health.app -eq 'aika-drops'){
    $existing=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$health.pid)
    if(-not $existing -or -not $existing.CommandLine -or -not $existing.CommandLine.Contains($script)){throw 'Processo da porta 7891 não corresponde a este coletor; reinício cancelado.'}
    Stop-Process -Id ([int]$health.pid)
    $deadline=(Get-Date).AddSeconds(8)
    while((Get-NetTCPConnection -LocalPort 7891 -State Listen -ErrorAction SilentlyContinue) -and (Get-Date) -lt $deadline){Start-Sleep -Milliseconds 200}
    $health=$null
}
if($health -and $health.app -eq 'aika-drops') {
    $serverPid=$health.pid
} else {
    $bound=Get-NetTCPConnection -State Listen -LocalPort 7891 -ErrorAction SilentlyContinue
    if($bound){throw 'A porta 7891 está ocupada por outro aplicativo.'}
    $stdout=Join-Path $data 'server.out.log'
    $stderr=Join-Path $data 'server.err.log'
    $child=Start-Process $python -ArgumentList ('"{0}" --host 0.0.0.0 --port 7891' -f $script) -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
    $serverPid=$child.Id
    $deadline=(Get-Date).AddSeconds(60)
    do {
        Start-Sleep -Milliseconds 300
        try {$health=Invoke-RestMethod 'http://127.0.0.1:7891/api/health' -TimeoutSec 3} catch {}
        if($child.HasExited){throw ('Servidor de drops encerrou. Veja '+$stderr)}
    } while((-not $health -or $health.app -ne 'aika-drops') -and (Get-Date) -lt $deadline)
    if(-not $health -or $health.app -ne 'aika-drops'){throw 'Servidor de drops não confirmou a inicialização.'}
}
$serverPid=$health.pid
. (Join-Path $PSScriptRoot 'process_elevation.ps1')
if(-not [HuntingElevationProof]::IsElevated($serverPid)){throw 'Servidor sem administrador; leitura dos clientes não confirmada.'}
$serverExecutable=(Get-Process -Id $serverPid).Path
$rule=Get-NetFirewallRule -Name 'AikaDrops7891' -ErrorAction SilentlyContinue
if(-not $rule){
    New-NetFirewallRule -Name 'AikaDrops7891' -DisplayName 'Aika Drops - rede local e Tailscale' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 7891 -Program $serverExecutable -RemoteAddress @('LocalSubnet','100.64.0.0/10') -Profile Any | Out-Null
} else {
    $rule | Get-NetFirewallApplicationFilter | Set-NetFirewallApplicationFilter -Program $serverExecutable | Out-Null
}
$addresses=@(Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.IPAddress -like '100.*' -or $_.IPAddress -like '192.168.*'} | Select-Object -ExpandProperty IPAddress)
@{pid=$serverPid;elevated=$true;started_at=(Get-Date).ToString('o');urls=@($addresses | ForEach-Object {'http://'+$_+':7891'});local_url='http://127.0.0.1:7891'} |
    ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\drops_started.json') -Encoding UTF8
