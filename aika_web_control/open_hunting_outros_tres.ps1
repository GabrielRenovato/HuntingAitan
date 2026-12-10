param([switch]$Resume)
$ErrorActionPreference = 'Stop'
$receipt = Join-Path $PSScriptRoot 'hunt_data\opened_outros_tres.json'
trap { $_ | Out-String | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'hunt_data\open_outros_tres_error.txt'); exit 1 }
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    $resumeArgument=if($Resume){' -Resume'}else{''}
    Start-Process powershell.exe -ArgumentList (('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath)+$resumeArgument) -Verb RunAs -WindowStyle Hidden
    exit 0
}
$opened = @()
foreach ($entry in @(
    @{name='Domination';script='open_domination.ps1';receipt='opened_domination.json'},
    @{name='ErzaSama';script='restart_hunting_erza.ps1';receipt='restarted_erza.json'},
    @{name='alfeim';script='open_alfeim.ps1';receipt='opened_alfeim.json'}
)) {
    # Os lançadores existentes param cooperativamente; não encerram jogos.
    & (Join-Path $PSScriptRoot $entry.script) -Resume:$Resume
    if (-not $?) { throw ('Falha ao abrir o Hunting de '+$entry.name) }
    $record = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot ('hunt_data\'+$entry.receipt)) | ConvertFrom-Json
    $process = Get-Process -Id $record.pid -ErrorAction Stop
    if (-not [HuntingElevationProof]::IsElevated($process.Id)) { throw ('Painel sem administrador: '+$entry.name) }
    $opened += @{name=$entry.name;pid=$process.Id;elevated=$true;hunt_started=$false;resume_requested=[bool]$Resume;opened_at=(Get-Date).ToString('o')}
    $opened | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
}
