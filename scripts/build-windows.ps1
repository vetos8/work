param(
    [Parameter(Mandatory = $true)]
    [string]$QtPrefix
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$qtPrefixPath = (Resolve-Path $QtPrefix).Path
$qtConfig = Join-Path $qtPrefixPath 'lib\cmake\Qt6'
$deployTool = Join-Path $qtPrefixPath 'bin\windeployqt.exe'

if (-not (Test-Path (Join-Path $qtConfig 'Qt6Config.cmake'))) {
    throw "Qt6Config.cmake was not found below: $qtConfig"
}
if (-not (Test-Path $deployTool)) {
    throw "windeployqt.exe was not found below: $deployTool"
}

Push-Location $root
try {
    cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release "-DQt6_DIR=$qtConfig"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    cmake --build build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    $bundle = Join-Path $root 'build\bundle'
    $release = Join-Path $root 'releases'
    Remove-Item $bundle -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $bundle, $release | Out-Null
    Copy-Item (Join-Path $root 'build\VetoBrowser.exe') $bundle

    & $deployTool --release --webenginecore --no-translations (Join-Path $bundle 'VetoBrowser.exe')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    $archive = Join-Path $release 'VetoBrowser-Windows.zip'
    Remove-Item $archive -Force -ErrorAction SilentlyContinue
    Compress-Archive -Path (Join-Path $bundle '*') -DestinationPath $archive
    Write-Host "Portable Windows build is ready: $archive"
}
finally {
    Pop-Location
}
