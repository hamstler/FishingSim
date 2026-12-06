# Local Unity build and test on Windows (the same steps as .github/workflows/unity.yml):
#   1. converts the models and pictures for Unity (Python venv with Pillow and NumPy),
#   2. builds the game with the project's editor in batch mode (BuildGame.Build),
#   3. optionally runs the smoke test and saves full-size screenshots.
#
#   powershell -ExecutionPolicy Bypass -File tools\unity\build_local.ps1            # convert + build
#   powershell -ExecutionPolicy Bypass -File tools\unity\build_local.ps1 -Smoke     # + automatic test with screenshots
#   powershell -ExecutionPolicy Bypass -File tools\unity\build_local.ps1 -SkipConvert -Run   # build and start the game
param(
    [switch]$SkipConvert,
    [switch]$Smoke,
    [switch]$Run,
    [switch]$Pictures,
    [int]$Quality = 3,
    [string]$Unity = ""
)
$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $Root
$Out = Join-Path $Root "build\local"
New-Item -ItemType Directory -Force -Path $Out | Out-Null

$editor = ((Get-Content 'unity/ProjectSettings/ProjectVersion.txt' -TotalCount 1) -split ':\s*', 2)[1]
if (-not $Unity) { $Unity = "C:\Program Files\Unity\Hub\Editor\$editor\Editor\Unity.exe" }
if (-not (Test-Path $Unity)) { throw "Unity $editor not found at $Unity (install it in Unity Hub, or pass -Unity <path to Unity.exe>)" }

if (-not $SkipConvert) {
    Write-Host "== converting models and pictures"
    $venv = Join-Path $Root "build\venv"
    if (-not (Test-Path "$venv\Scripts\python.exe")) {
        py -3 -m venv $venv
        & "$venv\Scripts\python.exe" -m pip install --quiet pillow numpy
    }
    $py = "$venv\Scripts\python.exe"
    $sa = Join-Path $Root "unity\Assets\StreamingAssets"
    & $py -I tools\unity\tres_to_json.py --out "$sa\data"
    & $py -I tools\unity\convert_glb.py assets\fish\meshy "$sa\Models\fish" --fish --max 2048
    & $py -I tools\unity\convert_glb.py assets\models "$sa\Models" --max 4096
    & $py -I tools\unity\convert_glb.py assets\characters "$sa\Models\characters" --max 2048
    & $py -I tools\unity\convert_glb.py assets\unity_lite\buildings "$sa\Models\buildings_lod" --max 1024
    & $py -I tools\unity\convert_textures.py assets\characters\textures "$sa\Models\characters\textures" --max 2048
    Get-ChildItem assets\textures -Directory | ForEach-Object {
        $dst = Join-Path "$sa\Textures" $_.Name
        & $py -I tools\unity\convert_textures.py $_.FullName $dst --max 8192 | Out-Null
        Copy-Item (Join-Path $_.FullName "*.json") $dst -ErrorAction SilentlyContinue
    }
}

Write-Host "== building (Unity batch mode; the log: build\local\unity.log)"
$exe = Join-Path $Out "Windows\FishingSim.exe"
$p = Start-Process -FilePath $Unity -Wait -PassThru -ArgumentList @(
    "-batchmode", "-quit", "-projectPath", "`"$Root\unity`"",
    "-executeMethod", "FishingSim.EditorTools.BuildGame.Build",
    "-buildTarget", "StandaloneWindows64", "-customBuildPath", "`"$exe`"",
    "-logFile", "`"$Out\unity.log`"")
if ($p.ExitCode -ne 0 -or -not (Test-Path $exe)) {
    Select-String -Path "$Out\unity.log" -Pattern "error|Exception|Shader error" | Select-Object -Last 40 | ForEach-Object { $_.Line }
    throw "The build failed (exit $($p.ExitCode)); see build\local\unity.log"
}
Write-Host "== built: $exe"

if ($Smoke) {
    Write-Host "== smoke test (screenshots in build\local\shots)"
    $env:FISHSIM_SMOKE = "1"; $env:FISHSIM_NO_SAVE = "1"
    $env:FISHSIM_SMOKE_DIR = Join-Path $Out "shots"; $env:FISHSIM_SMOKE_QUALITY = "$Quality"; $env:FISHSIM_SMOKE_VIEW = "2"
    $log = Join-Path $Out 'smoke.log'
    if (Test-Path -LiteralPath $log) { Remove-Item -LiteralPath $log }
    try {
        $g = Start-Process -FilePath $exe -Wait -PassThru -ArgumentList @("-screen-fullscreen", "0", "-screen-width", "1600", "-screen-height", "900", "-logFile", "`"$log`"")
    } finally {
        Remove-Item Env:FISHSIM_SMOKE, Env:FISHSIM_NO_SAVE, Env:FISHSIM_SMOKE_DIR, Env:FISHSIM_SMOKE_QUALITY, Env:FISHSIM_SMOKE_VIEW
    }
    if (Test-Path -LiteralPath $log) {
        Select-String -LiteralPath $log -Pattern "SMOKE|LOAD |Exception" | Where-Object { $_.Line -notmatch "SMOKE JPEG" } | ForEach-Object { $_.Line }
    }
    if ($g.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $log) -or
        -not (Select-String -LiteralPath $log -Pattern '^SMOKE OK( |$)' -Quiet)) {
        throw "Smoke test failed (exit $($g.ExitCode)); see $log"
    }
    Write-Host "== smoke exit $($g.ExitCode); screenshots: $Out\shots"
}
if ($Pictures) {
    # the fisheries' loading-screen pictures, rendered by the built game itself (Smoke.Pictures: 7 m over the pier,
    # clear sky, 17:20 and 10:00), copied into StreamingAssets/Menu for the next build
    Write-Host "== loading-screen pictures (build\local\shots\menu -> unity\Assets\StreamingAssets\Menu)"
    $env:FISHSIM_SMOKE = "1"; $env:FISHSIM_NO_SAVE = "1"; $env:FISHSIM_SMOKE_PICTURES = "1"
    $env:FISHSIM_SMOKE_DIR = Join-Path $Out "shots"
    $g = Start-Process -FilePath $exe -Wait -PassThru -ArgumentList @("-screen-fullscreen", "0", "-screen-width", "1920", "-screen-height", "1080", "-logFile", "`"$Out\pictures.log`"")
    Remove-Item Env:FISHSIM_SMOKE, Env:FISHSIM_NO_SAVE, Env:FISHSIM_SMOKE_PICTURES, Env:FISHSIM_SMOKE_DIR
    Select-String -Path "$Out\pictures.log" -Pattern "SMOKE|LOAD |Exception" | ForEach-Object { $_.Line }
    $menu = Join-Path $Root "unity\Assets\StreamingAssets\Menu"
    New-Item -ItemType Directory -Force -Path $menu | Out-Null
    Copy-Item (Join-Path $Out "shots\menu\*.jpg") $menu -Force
    Write-Host "== pictures exit $($g.ExitCode); rebuild to ship them"
}
if ($Run) { Start-Process -FilePath $exe }
