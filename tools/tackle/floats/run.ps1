$ErrorActionPreference = 'Stop'
$queue = 'X:/Gra/heavy-queue/run.sh'
$worker = Join-Path $PSScriptRoot 'worker.py'
$python = (Get-Command python.exe).Source
if (Test-Path -LiteralPath $queue) {
    $bash = 'C:/Program Files/Git/bin/bash.exe'
    & $bash $queue 'float-factory: FreeCAD and Blender' $python $worker @args
} else {
    & $python $worker @args
}
exit $LASTEXITCODE
