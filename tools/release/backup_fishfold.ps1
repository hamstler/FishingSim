# Run with PowerShell 7 from the local Fishfold build tree.
[CmdletBinding()]
param(
    [string]$Destination = 'W:\Fishfold-Backup',
    [string]$Release = '',
    [switch]$ArchiveLegacy,
    [switch]$RemoveVerifiedSources
)
$ErrorActionPreference='Stop'
$root=(Get-Item -LiteralPath "$PSScriptRoot\..\..").FullName
if ($RemoveVerifiedSources -and !$ArchiveLegacy) {throw 'Source deletion is restricted to legacy archives.'}
if ($ArchiveLegacy -and $root -ne 'X:\Gra\FishingSim\build\023') {throw 'Unexpected archive root.'}
if ($Destination -notmatch '^W:\\' -or !(Test-Path W:\)) {throw 'W: unavailable'}
$tag=if($ArchiveLegacy){'archive'}else{'snapshot'}
$out=Join-Path $Destination ("{0}-{1}" -f (Get-Date -Format yyyyMMdd-HHmmss),$tag)
if(Test-Path -LiteralPath $out){throw 'Backup already exists'}
$paths=@()
if ($ArchiveLegacy) {
    $paths=@('X:\Gra\git-corrupt-backup','X:\Gra\angler-factory-builds\bodies_backup_1213',
      'X:\Gra\angler-factory-builds\final_v11\angler_v03.json.bak',
      'X:\Gra\equipment-factory-builds\family_b\_old_r097','X:\Gra\equipment-factory-builds\family_b\_old_r097_57295dc')
    foreach($d in 'belt1','belt2','boot1','boot2','boot3','boot4k','bootFemale','bootFinal','bootFinal4K','detail3','detail4f','detailcam','pitch0','pitch5','pitch5f','pitch6f','trial1','trialFinal','trialGear'){
        $paths+=Join-Path $root $d
    }
    # Unity's generated Burst debug copies only. Never the corresponding player data.
    foreach($f in (& rg --files --hidden --no-ignore X:\Gra -g lib_burst_generated.txt)){
        if ($f -match '^(X:\\Gra\\.+\\(?:FishingSim|Fishfold)_BackUpThisFolder_ButDontShipItWithYourGame)\\(?:x86_64|lib_burst_generated)\\lib_burst_generated.txt$'){
            $paths+=$Matches[1]
        }
    }
} else {
    foreach($d in 'unity\Assets','unity\Packages','unity\ProjectSettings','assets','tools','test.csproj'){
        $paths+=Join-Path $root $d
    }
    if ($Release) {
        if ($Release -notmatch '^Fishfold-[a-zA-Z0-9._-]+$') {throw 'Invalid release name'}
        $paths+=Join-Path $root $Release
    }
}
$files=[Collections.Generic.List[object]]::new()
$directories=[Collections.Generic.List[string]]::new()
$bytes=0L
foreach($path in ($paths|Sort-Object -Unique)){
    if ($ArchiveLegacy -and !(Test-Path -LiteralPath $path)){continue}
    $item=Get-Item -Force -LiteralPath $path
    $parent=Split-Path $path
    while($parent){
        if((Get-Item -Force -LiteralPath $parent).Attributes -band [IO.FileAttributes]::ReparsePoint){throw $parent}
        $parent=Split-Path $parent
    }
    $entries=@($item)
    if($item.PSIsContainer){$entries+=@(Get-ChildItem -LiteralPath $path -Force -Recurse)}
    foreach($e in $entries){
        if($e.Attributes -band [IO.FileAttributes]::ReparsePoint){throw $e.FullName}
        if($e.PSIsContainer){$directories.Add($e.FullName);continue}
        if($ArchiveLegacy -and $path.StartsWith("$root\") -and $path -notmatch 'BackUpThisFolder' -and $e.Extension -ne '.png'){throw $e.FullName}
        if($ArchiveLegacy -and $path -match 'BackUpThisFolder' -and $e.Name -ne 'lib_burst_generated.txt'){throw $e.FullName}
        $bytes+=$e.Length
        $files.Add($e)
    }
}
if(!$files.Count){throw 'Nothing to copy'}
if((Get-PSDrive W).Free -lt ($bytes+512MB)){throw "Not enough space on W for $bytes bytes"}
$before=(Get-PSDrive X).Free
Write-Output "Copy $($files.Count) files, $bytes bytes to $out"
function BackupPath([string]$src) { Join-Path $out ($src.Substring(0,1)+'\'+$src.Substring(3)) }
foreach($dir in $directories){[void][IO.Directory]::CreateDirectory((BackupPath $dir))}
$manifest=foreach($f in $files){
    $dst=BackupPath $f.FullName
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
    [IO.File]::Copy($f.FullName,$dst,$false)
    $hash=(Get-FileHash -LiteralPath $dst -Algorithm SHA256).Hash
    if(!$hash -or $hash -ne (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash){throw $dst}
    [pscustomobject]@{Source=$f.FullName;Bytes=$f.Length;SHA256=$hash;Modified=$f.LastWriteTimeUtc.Ticks}
}
if(@(Get-ChildItem -LiteralPath $out -Force -File -Recurse).Count -ne $files.Count){throw 'File count mismatch'}
$manifest|Export-Csv -Encoding utf8 -LiteralPath (Join-Path $out 'SHA256.csv')
if($RemoveVerifiedSources){
    foreach($row in $manifest){
        $src=$row.Source
        if(!$src.StartsWith('X:\Gra\') -or (Get-Item -Force -LiteralPath $src).LastWriteTimeUtc.Ticks -ne $row.Modified){throw $src}
        if((Get-FileHash -LiteralPath $src).Hash -ne $row.SHA256 -or (Get-FileHash -LiteralPath (BackupPath $src)).Hash -ne $row.SHA256){throw $src}
        Remove-Item -LiteralPath $src -Force
    }
    foreach($dir in ($directories|Sort-Object Length -Descending)){
        if($dir.StartsWith('X:\Gra\') -and ![IO.Directory]::EnumerateFileSystemEntries($dir).GetEnumerator().MoveNext()){
            [IO.Directory]::Delete($dir,$false)
        }
    }
}
Write-Output "Verified $($files.Count) files. X free before $before after $((Get-PSDrive X).Free)"
