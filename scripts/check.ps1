$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
& ./scripts/run-local.ps1 -NoApp -Fresh
if ($LASTEXITCODE) {throw 'Node startup failed'}
& ./.venv/Scripts/python.exe scripts/check.py
if ($LASTEXITCODE) {throw 'Verification failed; inspect evidence/local-summary.json'}
