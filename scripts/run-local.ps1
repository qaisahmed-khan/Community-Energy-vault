param([switch]$Fresh,[switch]$NoApp)
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$root=(Get-Location).Path
New-Item -ItemType Directory -Force .local/secrets | Out-Null
$node=(Get-Command node.exe).Source
$py=Join-Path $root '.venv/Scripts/python.exe'
$pidPath=Join-Path $root '.local/processes.json'
$owned=@{}
if (Test-Path $pidPath) { $owned=Get-Content $pidPath -Raw | ConvertFrom-Json -AsHashtable }
$listening=Get-NetTCPConnection -LocalPort 8545 -State Listen -ErrorAction SilentlyContinue
if ($listening) {
    if (!$owned.node -or $listening.OwningProcess -notcontains $owned.node) {throw 'Port 8545 belongs to an unverified process; leave it untouched and stop or relocate it explicitly'}
    $proc=Get-CimInstance Win32_Process -Filter "ProcessId=$($owned.node)"
    if (!$proc.CommandLine.Contains($root)) {throw 'Node PID ownership no longer matches project'}
} else {
    $cli=Join-Path $root 'node_modules/hardhat/dist/src/cli.js'
    $proc=Start-Process -FilePath $node -ArgumentList @('"'+$cli+'"','node','--network','default','--hostname','127.0.0.1') -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $root '.local/secrets/node.log') -RedirectStandardError (Join-Path $root '.local/secrets/node.err')
    $owned.node=$proc.Id
    $owned | ConvertTo-Json | Set-Content $pidPath
    $ready=$false
    for($i=0;$i -lt 30;$i++) {Start-Sleep -Milliseconds 500; try { $r=Invoke-RestMethod -Uri http://127.0.0.1:8545 -Method Post -ContentType application/json -Body '{"jsonrpc":"2.0","id":1,"method":"eth_chainId","params":[]}'; if ($r.result -eq '0x7a69') {$ready=$true;break} } catch {} }
    if (!$ready) {throw 'Project node failed to start; inspect .local/secrets/node.err privately'}
}
if ($Fresh) { & $py -m cev.cli deploy --network local --fresh } else { & $py -m cev.cli deploy --network local }
if ($LASTEXITCODE) {throw 'Deployment validation failed'}
if (!$NoApp) {
    $alive=$false
    if ($owned.app) { $alive=$null -ne (Get-Process -Id $owned.app -ErrorAction SilentlyContinue) }
    if (!$alive) {
        $app=Start-Process -FilePath $py -ArgumentList @('-m','streamlit','run','app/Home.py','--server.address','127.0.0.1','--server.port','8501','--server.headless','true','--browser.gatherUsageStats','false') -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $root '.local/app.log') -RedirectStandardError (Join-Path $root '.local/app.err')
        $owned.app=$app.Id
    }
}
$owned | ConvertTo-Json | Set-Content $pidPath
Write-Output "Dashboard: http://127.0.0.1:8501 | node PID $($owned.node) | app PID $($owned.app)"
