$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
Set-Location (Split-Path $PSScriptRoot -Parent)
Write-Host 'Building MX2 for djay. Python 3.12 (64-bit) and the .NET 10 SDK must already be installed.'
if (-not (Get-Command dotnet -ErrorAction SilentlyContinue) -and -not $env:DOTNET) { throw 'Install the .NET 10 SDK (or set DOTNET) to build MX2MidiPort.exe.' }
py -3.12 -m venv .build-venv
if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12 from python.org, including Tcl/Tk and the Python launcher.' }
& .\.build-venv\Scripts\python.exe -m pip install --require-hashes -r distribution/requirements-windows-lock.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
& .\.build-venv\Scripts\python.exe distribution/build_desktop.py
if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
Write-Host 'Finished. Open release and run MX2 Companion for Windows.exe from the extracted workspace package.'
