[CmdletBinding()]
param(
    [string]$Destination,
    [string]$ArchiveCache,
    [switch]$CatalogAsset
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (!$Destination) { $Destination = Join-Path $root 'build\windows-preview-x64' }
if (!$ArchiveCache) { $ArchiveCache = Join-Path $root '.tools\downloads' }
$sources = Import-PowerShellDataFile -LiteralPath (Join-Path $PSScriptRoot 'WindowsPreviewSources.psd1')
$tools = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'WindowsTools.json') -Raw | ConvertFrom-Json
$compiler = Join-Path $env:SystemRoot 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (!(Test-Path -LiteralPath $compiler -PathType Leaf)) { throw 'The Windows .NET Framework C# compiler is unavailable.' }

$destinationPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
$cachePath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ArchiveCache)
[void][IO.Directory]::CreateDirectory($cachePath)
$resources = [ordered]@{}

foreach ($source in $sources.Backend, $sources.Chd, $tools.python) {
    $archive = Join-Path $cachePath $source.File
    if (!(Test-Path -LiteralPath $archive -PathType Leaf)) {
        $download = "$archive.$([Guid]::NewGuid().ToString('N')).part"
        try {
            if ($source.File -eq $sources.Backend.File) {
                & py -3 (Join-Path $PSScriptRoot 'ps2nr_sdk.py') $download
                if ($LASTEXITCODE) { throw 'ps2nr SDK export failed.' }
            } else { Invoke-WebRequest -UseBasicParsing -Uri $source.Url -OutFile $download }
            if ((Get-FileHash -LiteralPath $download).Hash -ne $source.SHA256) {
                throw "Downloaded source checksum mismatch for $($source.File)."
            }
            Move-Item -LiteralPath $download -Destination $archive
        } finally {
            if (Test-Path -LiteralPath $download -PathType Leaf) { Remove-Item -LiteralPath $download -Force }
        }
    }
    if ((Get-FileHash -LiteralPath $archive).Hash -ne $source.SHA256) {
        throw "Cached source checksum mismatch for $($source.File)."
    }
    $name = if ($source.File -eq $tools.python.File) { 'bootstrap/python.zip' } else { "support/sources/$($source.File)" }
    $resources[$name] = $archive
}

foreach ($name in 'Inspect-GameDisc.py', 'Run-PreparedWindows.py', 'PrepareWindows.py', 'Warm-Card.py', 'WindowsTools.json') {
    $resources["support/$name"] = Join-Path $PSScriptRoot $name
}
$resources['support/LICENSE'] = Join-Path $root 'LICENSE'
foreach ($name in 'gamecontrollerdb.txt', 'LICENSE', 'COMMIT') {
    $resources["support/third_party/gamecontrollerdb/$name"] = Join-Path $root "third_party/gamecontrollerdb/$name"
}
$resources['support/recomplauncher.json'] = Join-Path $root 'recomplauncher.json'
foreach ($name in ($sources.Patches + $sources.ReferencePatches + $sources.SetupPatches + 'LICENSE')) {
    $resources["support/patches/$name"] = Join-Path $root "patches\$name"
}
$resources['support/README.md'] = Join-Path $root 'docs\windows-preview-release-notes.md'

[void][IO.Directory]::CreateDirectory($destinationPath)
$exeName = if ($CatalogAsset) { 'TocaRecomp-Windows-x64.exe' } else { 'TocaRecomp.exe' }
$exe = Join-Path $destinationPath $exeName
$stage = [IO.Directory]::CreateDirectory((Join-Path $destinationPath ('.TocaRecomp-' + [Guid]::NewGuid().ToString('N')))).FullName
$response = Join-Path $stage 'compiler.rsp'
$stagedExe = Join-Path $stage $exeName
$backendInfo = Join-Path $stage 'WindowsBackend.json'
try {
    function Get-BackendKey([string[]]$Names) {
        $parts = @($sources.SetupRevision, $sources.Backend.SHA256, $sources.Chd.SHA256)
        $parts += @($Names | ForEach-Object { (Get-FileHash -LiteralPath $resources["support/patches/$_"]).Hash })
        $sha = [Security.Cryptography.SHA256]::Create()
        try {
            $hash = $sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($parts -join "`n"))
            [BitConverter]::ToString($hash).Replace('-', '').Substring(0, 12).ToLowerInvariant()
        } finally {
            $sha.Dispose()
        }
    }
    $info = [ordered]@{
        archive = $sources.GameArchive
        prefix = $sources.GamePrefix
        reference_serial = $sources.ReferenceSerial
        reference_elf = $sources.ReferenceElf
        reference_layout = $sources.ReferenceLayout
        reference_key = 'ref-' + (Get-BackendKey @())
        generic_key = Get-BackendKey ($sources.Patches + $sources.SetupPatches)
        backend_source = $sources.Backend
        chd_source = $sources.Chd
        common_patches = @($sources.Patches)
        reference_patches = @($sources.ReferencePatches)
        setup_patches = @($sources.SetupPatches)
        dependency_archives = @($sources.DependencyArchives)
    }
    [IO.File]::WriteAllText($backendInfo, ($info | ConvertTo-Json -Depth 4))
    $resources['support/WindowsBackend.json'] = $backendInfo

    $options = @('/nologo', '/optimize+', '/target:exe', '/platform:x64', '/reference:System.Windows.Forms.dll', '/reference:System.IO.Compression.dll', '/reference:System.IO.Compression.FileSystem.dll', "/out:`"$stagedExe`"", "/win32icon:`"$(Join-Path $root 'store-art/icon.ico')`"")
    foreach ($resource in $resources.GetEnumerator()) {
        $options += "/resource:`"$($resource.Value)`",$($resource.Key),private"
    }
    $options += '"' + (Join-Path $PSScriptRoot 'ToolIntegrity.cs') + '"'
    $options += '"' + (Join-Path $PSScriptRoot 'TocaRecomp.cs') + '"'
    [IO.File]::WriteAllLines($response, [string[]]$options, [Text.Encoding]::UTF8)
    & $compiler "@$response"
    if ($LASTEXITCODE -ne 0) { throw "Could not build the Windows launcher (exit code $LASTEXITCODE)." }
    for ($attempt = 1; ; $attempt++) {
        try {
            if ([IO.File]::Exists($exe)) {
                [IO.File]::Replace($stagedExe, $exe, [NullString]::Value, $true)
            } else {
                [IO.File]::Move($stagedExe, $exe)
            }
            break
        } catch [IO.IOException] {
            if ($attempt -ge 10 -or ![IO.File]::Exists($stagedExe)) { throw }
            Start-Sleep -Milliseconds 200
        }
    }
} finally {
    [IO.File]::Delete($response)
    [IO.File]::Delete($stagedExe)
    [IO.File]::Delete($backendInfo)
    [IO.Directory]::Delete($stage)
}
$profile = Join-Path $destinationPath 'recomplauncher.json'
Copy-Item -LiteralPath (Join-Path $root 'recomplauncher.json') -Destination $profile -Force
if ($CatalogAsset) {
    $hash = (Get-FileHash -LiteralPath $exe).Hash.ToLowerInvariant()
    [IO.File]::WriteAllText("$exe.sha256", "$hash  $exeName`n")
    $versionLine = & $exe --version
    if ($LASTEXITCODE -ne 0 -or $versionLine -cnotmatch '^TOCA Race Driver 3 Recompilation ([0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9.-]+)?)$') {
        throw 'Could not identify the version of the Windows catalog build.'
    }
    $zipName = "TocaRecomp-v$($Matches[1])-Windows-x64.zip"
    $zip = Join-Path $destinationPath $zipName
    Compress-Archive -LiteralPath @($exe, $profile) -DestinationPath $zip -Force
    $zipHash = (Get-FileHash -LiteralPath $zip).Hash.ToLowerInvariant()
    [IO.File]::WriteAllText("$zip.sha256", "$zipHash  $zipName`n")
}
Write-Host "Windows preview executable built at $exe"
