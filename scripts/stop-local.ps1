$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$root=(Get-Location).Path
$pidPath=Join-Path $root '.local/processes.json'
if (Test-Path $pidPath) {
    $owned=Get-Content $pidPath -Raw | ConvertFrom-Json -AsHashtable
    foreach($task in @('node','app')) {
        if ($owned[$task]) {
            $proc=Get-CimInstance Win32_Process -Filter "ProcessId=$($owned[$task])"
            if ($proc -and ($proc.CommandLine.Contains($root) -or ($task -eq 'app' -and $proc.ExecutablePath.StartsWith($root)))) { Stop-Process -Id $owned[$task] }
        }
    }
}
