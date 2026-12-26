[CmdletBinding()]
param(
    [Alias('Iso')]
    [string]$Disc,
    [switch]$Fullscreen,
    [switch]$Widescreen,
    [switch]$WideCamera,
    [switch]$NoSave,
    [uint32]$FrameLimit = 0,
    [string]$PreparedDirectory,
    [string]$DataDirectory,
    [string]$CompilerPath,
    [string]$RoadAmericaDirectory,
    [string]$DtmModDirectory,
    [pscustomobject]$DiscIdentity,
    [switch]$ReferenceLayout,
    [switch]$ValidateOnly,
    [switch]$Help
)

if ($Help) {
    @'
Usage: Play-RecompiledToca.ps1 -Disc <path> [-PreparedDirectory <path>] [-DataDirectory <path>] [-Fullscreen] [-NoSave] [-FrameLimit <count>]

Launch the local Windows build for SLUS-21182 v1.02 from an ISO, DVD CHD, or extracted disc folder.
The launcher checks the disc's boot executable and archive layout before starting the runner.
DVD CHD requires a runner built with libchdr. -Iso remains an alias for -Disc.
Use -PreparedDirectory to run a prepared copy containing ps2run.exe and its runtime files.
Use -DataDirectory to choose where to keep saves and runtime files.
Use -RoadAmericaDirectory to load a locally generated Road America add-on with its own memory card.
Use -DtmModDirectory to load local DTM overlays with a separate memory card.
The game uses its own portable memory card. Use -NoSave to run without a card.
Set -FrameLimit to close automatically after a fixed number of guest frames.
Set -ValidateOnly to check the disc without launching the runner.
See docs/native-recompilation.md for build instructions.
'@
    exit 0
}

$ErrorActionPreference = 'Stop'
if (!$Disc -or !(Test-Path -LiteralPath $Disc)) {
    [Console]::Error.WriteLine('Pass a SLUS-21182 v1.02 ISO, DVD CHD, or extracted disc folder with -Disc.')
    exit 2
}
$discPath = (Resolve-Path -LiteralPath $Disc).Path
$isFolder = Test-Path -LiteralPath $discPath -PathType Container
$isChd = !$isFolder -and [IO.Path]::GetExtension($discPath) -ieq '.chd'
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root '.tools\ps2-native-recomp-6753caa7e348e86d3a47f1337602522bc476d17e'

if (!$DiscIdentity) {
    $sources = Import-PowerShellDataFile -LiteralPath (Join-Path $PSScriptRoot 'WindowsPreviewSources.psd1')
    $python = Join-Path $backend 'tools\portable\python\python.exe'
    $priorReader = $env:PS2_DVD_READER
    try {
        if ($isChd -or $isFolder) {
            $readerBuild = if ($isFolder) { 'dvd-reader-folder' } else { 'dvd-reader' }
            $env:PS2_DVD_READER = Join-Path $backend "build\$readerBuild\ps2dvdread.exe"
        }
        $identityJson = & $python -B -I (Join-Path $PSScriptRoot 'Inspect-GameDisc.py') $backend (Join-Path $root 'recomplauncher.json') RDH $discPath
        if ($LASTEXITCODE -ne 0) { exit 2 }
        $DiscIdentity = $identityJson | ConvertFrom-Json
    } finally {
        $env:PS2_DVD_READER = $priorReader
    }
    $ReferenceLayout = $DiscIdentity.serial -eq $sources.ReferenceSerial -and
        $DiscIdentity.elf -eq $sources.ReferenceElf -and $DiscIdentity.layout -eq $sources.ReferenceLayout
    if (!$ReferenceLayout) {
        [Console]::Error.WriteLine('Use TocaRecomp.exe to prepare a runner for this disc.')
        exit 2
    }
}
if ($ValidateOnly) { exit 0 }

function Quote-RunnerPath([string]$Path) {
    # Double trailing backslashes before the closing quote in a Windows command line.
    return '"' + ($Path -replace '(\\+)$', '$1$1') + '"'
}

$compiler = $CompilerPath
if (!$ValidateOnly -or $isFolder -or $isChd) {
    if ($PreparedDirectory) {
        if (!(Test-Path -LiteralPath $PreparedDirectory -PathType Container)) {
            [Console]::Error.WriteLine('Pass an existing prepared directory with -PreparedDirectory.')
            exit 2
        }
        $gameDir = (Resolve-Path -LiteralPath $PreparedDirectory).Path
        $runner = Join-Path $gameDir 'ps2run.exe'
        $tempDir = Join-Path $gameDir 'temp'
    } else {
        $runner = Join-Path $backend 'build\native-toca-slus-21182\ps2run.exe'
        $gameDir = Join-Path $backend 'games\toca-slus-21182'
        if (!$compiler) { $compiler = Join-Path $backend 'tools\portable\llvm-mingw\bin\clang++.exe' }
        $tempDir = Join-Path $backend 'temp'
    }
    if (!(Test-Path -LiteralPath $runner -PathType Leaf) -or !(Test-Path -LiteralPath $gameDir -PathType Container)) {
        [Console]::Error.WriteLine('The local recompilation is incomplete. See docs/native-recompilation.md.')
        exit 3
    }
    if ($DataDirectory) {
        $gameDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($DataDirectory)
        $tempDir = Join-Path $gameDir 'temp'
    }

    $displayMode = if ($Fullscreen) { '--fullscreen' } else { '--window' }
    $runnerArgs = @('--disc', (Quote-RunnerPath $discPath), '--game-dir', (Quote-RunnerPath $gameDir), $displayMode)
    if ($DiscIdentity.video -eq 'PAL') { $runnerArgs += '--pal' }
    if ($RoadAmericaDirectory) {
        if (!(Test-Path -LiteralPath $RoadAmericaDirectory -PathType Container)) {
            [Console]::Error.WriteLine('Pass a generated Road America add-on directory.')
            exit 2
        }
        $addonPath = (Resolve-Path -LiteralPath $RoadAmericaDirectory).ProviderPath
        $runnerArgs += @('--road-america', (Quote-RunnerPath $addonPath))
    }
    if ($DtmModDirectory) {
        if (!(Test-Path -LiteralPath $DtmModDirectory -PathType Container)) {
            [Console]::Error.WriteLine('Pass a DTM mod directory.')
            exit 2
        }
        $dtmPath = (Resolve-Path -LiteralPath $DtmModDirectory).ProviderPath
        $runnerArgs += @('--dtm-mod', (Quote-RunnerPath $dtmPath))
    }
    if (!$NoSave) {
        $cardName = if ($RoadAmericaDirectory) { 'road-america.ps2' } else { "toca-$($DiscIdentity.serial.ToLowerInvariant()).ps2" }
        if ($DtmModDirectory) {
            $cardName = if ($RoadAmericaDirectory) { 'road-america-dtm.ps2' } else { 'dtm-mod.ps2' }
        }
        $memoryCard = Join-Path $gameDir $cardName
        $runnerArgs += @('--memcard', (Quote-RunnerPath $memoryCard))
    }
    if ($WideCamera) { $env:PS2_WIDE_CAMERA = "1" }
    if ($Widescreen -or $WideCamera) { $runnerArgs += '--widescreen' }
    if ($FrameLimit) {
        $runnerArgs += @('--frames', $FrameLimit)
    }
}

$previousCompiler = $env:PS2_VU_CXX
$previousTemp = $env:TEMP
$previousTmp = $env:TMP
$previousEfuTiming = $env:PS2_TOCA_EFU_TIMING
try {
    New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
    if ($compiler -and (Test-Path -LiteralPath $compiler -PathType Leaf)) {
        $env:PS2_VU_CXX = $compiler
    }
    $env:TEMP = $tempDir
    $env:TMP = $tempDir
    if (!$previousEfuTiming) {
        $env:PS2_TOCA_EFU_TIMING = '1'
    }
    $startInfo = [Diagnostics.ProcessStartInfo]::new($runner, ($runnerArgs -join ' '))
    $startInfo.WorkingDirectory = $gameDir
    $startInfo.UseShellExecute = $false
    $process = [Diagnostics.Process]::Start($startInfo)
    try {
        $process.WaitForExit()
        $exitCode = $process.ExitCode
    } finally {
        $process.Dispose()
    }
} finally {
    $env:PS2_VU_CXX = $previousCompiler
    $env:TEMP = $previousTemp
    $env:TMP = $previousTmp
    $env:PS2_TOCA_EFU_TIMING = $previousEfuTiming
}
exit $exitCode
