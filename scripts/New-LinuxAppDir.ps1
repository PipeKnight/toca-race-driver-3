[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Destination,
    [Parameter(Mandatory)][ValidatePattern('^[0-9][a-zA-Z0-9.-]*$')][string]$Version,
    [Parameter(Mandatory)][string]$ArchiveCache
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$profile = Import-PowerShellDataFile -LiteralPath (Join-Path $PSScriptRoot 'WindowsPreviewSources.psd1')
$stage = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
if (Test-Path -LiteralPath $stage) { throw 'Choose a new AppDir staging path.' }
foreach ($source in $profile.Backend, $profile.Chd) {
    $archive = Join-Path $ArchiveCache $source.File
    if ((Get-FileHash -LiteralPath $archive).Hash -ne $source.SHA256) {
        throw "Source archive checksum mismatch for $($source.File)."
    }
}
$support = Join-Path $stage 'support'
$archives = Join-Path $support 'sources'
$patchDir = Join-Path $support 'patches'
[void][IO.Directory]::CreateDirectory($archives)
[void][IO.Directory]::CreateDirectory($patchDir)
Copy-Item -LiteralPath (Join-Path $ArchiveCache $profile.Backend.File) -Destination (Join-Path $archives 'backend.zip')
Copy-Item -LiteralPath (Join-Path $ArchiveCache $profile.Chd.File) -Destination (Join-Path $archives 'libchdr.tar.gz')
foreach ($patch in ($profile.Patches + $profile.ReferencePatches + $profile.SetupPatches | Where-Object { $_ })) {
    $contents = [IO.File]::ReadAllText((Join-Path $root "patches/$patch")).Replace("`r`n", "`n")
    [IO.File]::WriteAllText((Join-Path $patchDir $patch), $contents)
}
Copy-Item -LiteralPath (Join-Path $root 'LICENSE') -Destination $support
Copy-Item -LiteralPath (Join-Path $root 'patches/LICENSE') -Destination $patchDir
$padDir = Join-Path $support 'third_party/gamecontrollerdb'
[void][IO.Directory]::CreateDirectory($padDir)
foreach ($file in 'gamecontrollerdb.txt', 'LICENSE', 'COMMIT') { Copy-Item -LiteralPath (Join-Path $root "third_party/gamecontrollerdb/$file") -Destination $padDir }
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Inspect-GameDisc.py') -Destination $support
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Warm-Card.py') -Destination $support
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Warm-Programs.py') -Destination $support
foreach ($file in 'LinuxPortableTools.sh', 'LinuxCompiler.sh', 'linux-sdk.explicit') {
    $contents = [IO.File]::ReadAllText((Join-Path $PSScriptRoot $file)).Replace("`r`n", "`n")
    [IO.File]::WriteAllText((Join-Path $support $file), $contents)
}
Copy-Item -LiteralPath (Join-Path $root 'recomplauncher.json') -Destination $stage
Copy-Item -LiteralPath (Join-Path $root 'store-art/icon.png') -Destination (Join-Path $stage 'toca-recomp.png')

$basePatches = $profile.Patches + $profile.SetupPatches | Where-Object { $_ }
$game = @(
    "release_version='$Version'"
    "release_name='$($profile.LinuxName)'"
    "game_title='$($profile.GameTitle)'"
    "game_archive='$($profile.GameArchive)'"
    "game_prefix='$($profile.GamePrefix)'"
    "backend_sha='$($profile.Backend.SHA256.ToLowerInvariant())'"
    "chd_sha='$($profile.Chd.SHA256.ToLowerInvariant())'"
    "chd_directory='$($profile.Chd.Directory)'"
    "reference_serial='$($profile.ReferenceSerial)'"
    "reference_elf='$($profile.ReferenceElf)'"
    "reference_layout='$($profile.ReferenceLayout)'"
    "base_patches=($($basePatches -join ' '))"
    "reference_patches=($($profile.ReferencePatches -join ' '))"
)
[IO.File]::WriteAllText((Join-Path $support 'game.env'), ($game -join "`n") + "`n")
$desktop = @(
    '[Desktop Entry]'
    'Type=Application'
    "Name=$($profile.GameTitle) Recompilation"
    'Exec=AppRun'
    'Icon=toca-recomp'
    'Categories=Game;SportsGame;'
    'Terminal=true'
)
[IO.File]::WriteAllText((Join-Path $stage 'toca-recomp.desktop'), ($desktop -join "`n") + "`n")
$appRun = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'AppRun')).Replace("`r`n", "`n")
[IO.File]::WriteAllText((Join-Path $stage 'AppRun'), $appRun)
Write-Host "Staged the Linux AppDir at $stage"
