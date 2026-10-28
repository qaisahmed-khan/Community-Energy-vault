$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:DOTENV_SEPOLIA='1'
Get-Content .local/secrets/sepolia.env | ForEach-Object { if ($_ -match '^([A-Z_]+)=(.*)$') { [Environment]::SetEnvironmentVariable($Matches[1],$Matches[2],'Process') } }
& .venv/Scripts/python.exe -m cev.cli deploy --network sepolia
if ($LASTEXITCODE) {throw 'Sepolia deploy/preflight failed'}
& .venv/Scripts/python.exe -m cev.cli demo --network sepolia --scenario golden
if ($LASTEXITCODE) {throw 'Sepolia annual route pending; resume this command after inspecting intents'}
& .venv/Scripts/python.exe -m cev.cli governance-demo --network sepolia
if ($LASTEXITCODE) {throw 'Sepolia governance pending'}
& .venv/Scripts/python.exe -m cev.cli export --network sepolia --output evidence/sepolia.json
