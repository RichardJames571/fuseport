# RecompLauncher's setup step for fuseport, started by builder\launcher_setup.bat (see recomplauncher.json).
#
# What FuseportBuilder.exe does when a player presses Build, without its window: gets the two tools once (the
# embeddable Python from python.org and the llvm-mingw compiler, the same pinned versions and SHA-256 sums as
# FuseportBuilder.cpp, into the same tools\ folder, so both ways share them), then runs builder.py --prepare, which
# builds the game into fuseport\ from the player's own dump and prints "progress <0..1> <text>" lines for the launcher.
#
# The player's files: FUSEPORT_GAME (the .3ds / .cci) and FUSEPORT_UPDATE (the 2.2.0 update .cia). Both left out:
# built again from what the last build kept (the launcher does that after an update of this release).
# FUSEPORT_TEXTURES, FUSEPORT_LANGUAGES, FUSEPORT_JAPANESE, FUSEPORT_SAVE, FUSEPORT_BOOT9, FUSEPORT_SEEDDB and
# FUSEPORT_AESKEYS (the optional extras) are read by builder.py itself (EXTRAS).
$ErrorActionPreference = 'Stop'
# (the launcher reads UTF-8: file names in Python's lines keep their letters; fails without a console, harmless)
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false } catch { }
$ProgressPreference = 'SilentlyContinue'  # (Invoke-WebRequest's own progress bar makes it many times slower)
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$Builder = $PSScriptRoot
$Release = Split-Path -Parent $Builder
$Tools = Join-Path $Release 'tools'

$PyUrl = 'https://www.python.org/ftp/python/3.12.8/python-3.12.8-embed-amd64.zip'
$PySha = '8d3f33be9eb810f2 3c102f08475af285 4e50484b8e4e0627 5e937be61ce3d2fb'
$PyDir = 'python-3.12.8'
$CcUrl = 'https://github.com/mstorsjo/llvm-mingw/releases/download/20241217/llvm-mingw-20241217-msvcrt-x86_64.zip'
$CcSha = '8bbdec3b424c7e54 0bd47f3526c8f395 0c3066e0c8919752 869211c9a513396e'
$CcDir = 'llvm-mingw-20241217-msvcrt-x86_64'
# (the sums are written in groups, as in FuseportBuilder.cpp; the spaces are taken out before comparing)

function Say($text) { [Console]::Out.WriteLine($text); [Console]::Out.Flush() }

# a zip from url, checked against its SHA-256, unpacked into tools\<dir> (top: the zip's own top folder, taken off)
function Get-Tool($what, $url, $sha, $dir, $top, $at) {
    $dest = Join-Path $Tools $dir
    if (Test-Path $dest) { return }
    New-Item -ItemType Directory -Force -Path $Tools | Out-Null
    $zip = Join-Path $Tools "$dir.zip.part"
    $tmp = Join-Path $Tools "$dir.part"
    Say "progress $at Getting $what (once)"
    Say "Downloading $url"
    Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing -UserAgent 'fuseport-builder'
    $got = (Get-FileHash -Algorithm SHA256 -Path $zip).Hash.ToLower()
    if ($got -ne ($sha -replace ' ', '')) {
        Remove-Item -Force $zip
        throw "the download of $what did not match its checksum (got $got): try again"
    }
    Say "Unpacking $what"
    if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    $tar = Join-Path $env:SystemRoot 'System32\tar.exe'
    $ok = $false
    if ((Test-Path $tar) -and -not $env:FUSEPORT_TEST_NO_TAR) {
        # (under 'Stop', Windows PowerShell would end the script at tar's first line on stderr, before the fallback)
        $eap = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        $tarzip = if ($env:FUSEPORT_TEST_TAR_FAIL) { "$zip.missing" } else { $zip }  # (tests: tar failing)
        try { & $tar -xf $tarzip -C $tmp 2>&1 | ForEach-Object { Say "$_" }; $ok = $LASTEXITCODE -eq 0 } catch { $ok = $false }
        $ErrorActionPreference = $eap
        if (-not $ok) { Say "tar could not unpack $what, trying .NET" }
    }
    if (-not $ok) {
        # (tar fails on some PCs: .NET's own zip reader, into a fresh folder)
        if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
        New-Item -ItemType Directory -Force -Path $tmp | Out-Null
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        try { [System.IO.Compression.ZipFile]::ExtractToDirectory($zip, $tmp) }
        catch { throw "could not unpack $what ($($_.Exception.Message))" }
    }
    $src = if ($top) { Join-Path $tmp $top } else { $tmp }
    Move-Item -Path $src -Destination $dest
    if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
    Remove-Item -Force $zip
}

try {
    Say 'progress 0 Getting ready'
    Get-Tool 'Python (about 11 MB)' $PyUrl $PySha $PyDir $null 0.01
    Get-Tool 'the compiler (llvm-mingw, about 170 MB)' $CcUrl $CcSha $CcDir $CcDir 0.03
} catch {
    Say "Setup failed: $($_.Exception.Message)"
    exit 2
}

$py = Join-Path (Join-Path $Tools $PyDir) 'python.exe'
$argv = @('-X', 'utf8', '-u', (Join-Path $Builder 'builder.py'), '--prepare')
if ($env:FUSEPORT_GAME) { $argv += "--base=$env:FUSEPORT_GAME" }
if ($env:FUSEPORT_UPDATE) { $argv += "--update=$env:FUSEPORT_UPDATE" }
# (Continue: under Stop, Windows PowerShell 5.1 would end the step at the first line Python writes to stderr)
$ErrorActionPreference = 'Continue'
& $py @argv
exit $LASTEXITCODE
