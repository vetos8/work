# Builds a distributable Windows installer. Run from PowerShell on Windows.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

if (-not (Get-Command candle.exe -ErrorAction SilentlyContinue)) {
    Write-Error @"
WiX Toolset 3.11+ is required by jpackage to create a .exe installer.
Install it and add its bin directory to PATH, for example:
  choco install wixtoolset --version=3.11.2 -y
Then open a new PowerShell window and run this script again.
"@
}

Push-Location $root
try {
    & .\gradlew.bat clean test createWindowsExe --no-daemon
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    $releaseDirectory = Join-Path $root 'releases'
    New-Item -ItemType Directory -Force -Path $releaseDirectory | Out-Null
    $installer = Get-ChildItem -Path (Join-Path $root 'build\jpackage\windows') -Filter '*.exe' | Select-Object -First 1
    if ($null -eq $installer) {
        throw 'jpackage finished but did not create an installer.'
    }

    Copy-Item $installer.FullName -Destination $releaseDirectory -Force
    Write-Host "Installer ready: $(Join-Path $releaseDirectory $installer.Name)"
}
finally {
    Pop-Location
}
