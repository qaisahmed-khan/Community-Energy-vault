param([string]$Python='python')
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (!(Test-Path .venv/Scripts/python.exe)) { & $Python -m venv .venv; if ($LASTEXITCODE) { throw 'venv creation failed' } }
$py=Join-Path (Get-Location) '.venv/Scripts/python.exe'
& $py -m pip install -r requirements.lock
if ($LASTEXITCODE) { throw 'Python dependencies failed' }
& $py -m pip install --no-deps --no-build-isolation -e .
if ($LASTEXITCODE) { throw 'Python project install failed' }
if (Get-Command npm.cmd -ErrorAction SilentlyContinue) { & npm.cmd ci; if ($LASTEXITCODE) {throw 'npm ci failed'}; & npm.cmd run build }
elseif (Test-Path .tools/npm/package/bin/npm-cli.js) { & node .tools/npm/package/bin/npm-cli.js ci; if ($LASTEXITCODE) {throw 'npm ci failed'}; & node .tools/npm/package/bin/npm-cli.js run build }
else {throw 'Install Node 24 including npm, then rerun bootstrap'}
if ($LASTEXITCODE) {throw 'Build failed'}
