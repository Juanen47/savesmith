<#
.SYNOPSIS
    Builds Savesmith's Windows installer: embedded Python + Savesmith's code + its two libraries, packed by Inno Setup.

.DESCRIPTION
    1. Downloads the official embeddable Python (pinned version and SHA-256) into packaging\cache.
    2. Lays out build\Savesmith: python\ (with cryptography and psutil in Lib\site-packages), core\, vendor\, games\kcd2\,
       savesmith.pyw and the licence files. No saves, no kcd2-cheat tables, no local references.
    3. Runs Inno Setup (ISCC.exe) on packaging\savesmith.iss, which writes dist\Savesmith-Setup-<version>.exe.

    Needs a Python 3 with pip on the PATH (only to fetch the wheels) and Inno Setup 6.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File packaging\build.ps1
#>
[CmdletBinding()]
param(
    [string]$Iscc = ''
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$PyVersion = '3.13.17'
$PySha256 = '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38'
$PyTag = '313'

$Repo = Split-Path -Parent $PSScriptRoot
$Cache = Join-Path $PSScriptRoot 'cache'
$Build = Join-Path $Repo 'build\Savesmith'
$Dist = Join-Path $Repo 'dist'
$Version = (Get-Content (Join-Path $Repo 'VERSION') -Raw).Trim()

Write-Host "Savesmith $Version"

# ---- 1. embeddable Python
New-Item -ItemType Directory -Force $Cache | Out-Null
$PyZip = Join-Path $Cache "python-$PyVersion-embed-amd64.zip"
if (-not (Test-Path $PyZip)) {
    Write-Host "Downloading Python $PyVersion (embeddable)"
    Invoke-WebRequest "https://www.python.org/ftp/python/$PyVersion/python-$PyVersion-embed-amd64.zip" -OutFile $PyZip
}
$hash = (Get-FileHash $PyZip -Algorithm SHA256).Hash.ToLower()
if ($hash -ne $PySha256) {
    Remove-Item $PyZip
    throw "The Python download doesn't match its pinned SHA-256 ($hash)"
}

# ---- 2. layout
if (Test-Path $Build) { Remove-Item -Recurse -Force $Build }
New-Item -ItemType Directory -Force $Build | Out-Null
$Py = Join-Path $Build 'python'
Expand-Archive $PyZip -DestinationPath $Py

# The ._pth file decides sys.path in an embedded Python (PYTHONPATH is ignored): add site-packages and vendor\,
# where Savesmith's PS5 transfer modules (python -m poc.…) live.
Set-Content -Encoding ascii (Join-Path $Py "python$PyTag._pth") @(
    "python$PyTag.zip", '.', 'Lib\site-packages', '..\vendor', 'import site')

Write-Host 'Fetching cryptography and psutil (wheels for this Python)'
python -m pip install --disable-pip-version-check --quiet --only-binary=:all: --platform win_amd64 `
    --python-version $PyVersion --implementation cp --target (Join-Path $Py 'Lib\site-packages') `
    -r (Join-Path $Repo 'requirements.txt')
if ($LASTEXITCODE) { throw 'pip failed' }

$skip = @('__pycache__', '*.pyc', 'out', 'saves', 'work', 'items.csv', 'perks.csv', '*.zip', '*.whs', '*.sfo')
foreach ($d in 'core', 'vendor', 'games') {
    robocopy (Join-Path $Repo $d) (Join-Path $Build $d) /E /NFL /NDL /NJH /NJS /NP /XD $skip /XF $skip | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "copy of $d failed" }
}
foreach ($f in 'savesmith.pyw', 'LICENSE', 'NOTICE', 'README.md', 'README.es.md', 'VERSION') {
    Copy-Item (Join-Path $Repo $f) $Build
}
Copy-Item (Join-Path $PSScriptRoot 'savesmith.ico') $Build

# Quick check: the bundled Python must import Savesmith and its libraries on its own.
& (Join-Path $Py 'python.exe') -c "import sys; sys.path.insert(0, r'$Build\core'); import cryptography, psutil, webserver, poc.dt_source; webserver.load_pages(); print('bundle ok')"
if ($LASTEXITCODE) { throw 'the bundled Python cannot load Savesmith' }

# ---- 3. installer
if (-not $Iscc) {
    $Iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
              "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $Iscc) { throw 'Inno Setup 6 (ISCC.exe) not found: install it or pass -Iscc' }
New-Item -ItemType Directory -Force $Dist | Out-Null
& $Iscc /Q "/DAppVersion=$Version" "/DBuildDir=$Build" "/DOutDir=$Dist" (Join-Path $PSScriptRoot 'savesmith.iss')
if ($LASTEXITCODE) { throw 'Inno Setup failed' }
Get-ChildItem $Dist "Savesmith-Setup-$Version.exe" | ForEach-Object {
    Write-Host ("{0}  {1:N1} MB  SHA-256 {2}" -f $_.Name, ($_.Length / 1MB), (Get-FileHash $_.FullName).Hash.ToLower())
}
