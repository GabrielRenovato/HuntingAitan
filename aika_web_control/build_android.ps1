param([switch]$Verify)
$ErrorActionPreference='Stop'
$project=Join-Path $PSScriptRoot 'mobile_android'
$cache=Join-Path $env:LOCALAPPDATA 'AikaDrops'
$tools=Join-Path $cache 'build-tools'
$work=Join-Path $cache 'android-build'
$sdk=Join-Path $env:LOCALAPPDATA 'Android\Sdk'
New-Item -ItemType Directory -Path $tools,$work,(Join-Path $work 'app') -Force | Out-Null
$old=Join-Path $project '.tools'
if((Test-Path -LiteralPath $old) -and -not (Test-Path -LiteralPath (Join-Path $tools 'gradle-8.11.1'))) {
    # O cache migra da pasta sincronizada para um diretório local explicitamente limitado.
    $source=[IO.Path]::GetFullPath($old)
    $target=[IO.Path]::GetFullPath($tools)
    if($source -ne [IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'mobile_android\.tools')) -or
       -not $target.StartsWith([IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'AikaDrops'))+'\')) {throw 'Destino do cache fora da pasta esperada.'}
    foreach($entry in Get-ChildItem -LiteralPath $source){Move-Item -LiteralPath $entry.FullName -Destination $target}
}
$gradle=Join-Path $tools 'gradle-8.11.1\bin\gradle.bat'
if(-not (Test-Path -LiteralPath $gradle)){
    $zip=Join-Path $tools 'gradle-8.11.1-bin.zip'
    $url='https://services.gradle.org/distributions/gradle-8.11.1-bin.zip'
    Invoke-WebRequest $url -OutFile $zip
    $hash=(Invoke-RestMethod ($url+'.sha256')).Trim()
    if((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $hash){throw 'Checksum do Gradle divergente.'}
    Expand-Archive -LiteralPath $zip -DestinationPath $tools -Force
}
foreach($file in @('settings.gradle','build.gradle','gradle.properties')){Copy-Item -LiteralPath (Join-Path $project $file) -Destination $work -Force}
Copy-Item -LiteralPath (Join-Path $project 'app\build.gradle') -Destination (Join-Path $work 'app') -Force
Copy-Item -LiteralPath (Join-Path $project 'app\src') -Destination (Join-Path $work 'app') -Recurse -Force
[IO.File]::WriteAllText((Join-Path $work 'local.properties'),('sdk.dir='+$sdk.Replace('\','/')),[Text.UTF8Encoding]::new($false))
$tasks=@('assembleDebug')
if($Verify){$tasks+=@('lintDebug','testDebugUnitTest','assembleDebugAndroidTest')}
& $gradle -p $work @tasks --console plain
if($LASTEXITCODE -ne 0){throw 'Compilação Android falhou.'}
$download=Join-Path $PSScriptRoot 'downloads'
New-Item -ItemType Directory -Path $download -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $work 'app\build\outputs\apk\debug\app-debug.apk') -Destination (Join-Path $download 'AikaDrops.apk') -Force
Get-FileHash -LiteralPath (Join-Path $download 'AikaDrops.apk') -Algorithm SHA256
