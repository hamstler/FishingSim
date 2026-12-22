$ErrorActionPreference='Stop'
$root=(Get-Location).Path
$out=Join-Path $root 'assets/models/plants'
$cad=Join-Path $HOME 'AppData/Local/Programs/FreeCAD 26.3/bin/python.exe'
$blender='C:/Program Files/Blender Foundation/Blender 5.3/blender.exe'
foreach($script in 'reed_plan','bank_mesh'){
    if($script -eq 'bank_mesh'){
        & $cad "$PSScriptRoot/bank_cad.py" $out
        if($LASTEXITCODE){throw 'FreeCAD'}
    }
    $dest=if($script -eq 'reed_plan'){Join-Path $out 'common_reed.glb'}else{$out}
    & $blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python "$PSScriptRoot/$script.py" -- $dest
    if($LASTEXITCODE){throw $script}
}
