# Builds the mod's ROM on Windows. Started by Build-Windows.bat.
#
# The build runs in WSL (Windows Subsystem for Linux) with Ubuntu, which this script offers to install. The ROM is
# taken from the rom folder, or picked with a file dialog.

$ModDir = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$OutDir = Join-Path $ModDir 'out'
$RomDir = Join-Path $ModDir 'rom'
$Wsl = Join-Path $env:SystemRoot 'System32\wsl.exe'
# Ask wsl.exe for UTF-8 output instead of UTF-16
$env:WSL_UTF8 = '1'

function Write-Step([string]$Message) {
    Write-Host ''
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Exit-WithError([string]$Message) {
    Write-Host ''
    Write-Host $Message -ForegroundColor Red
    exit 1
}

function Get-WslDistros {
    $output = & $Wsl --list --quiet 2>$null
    if ($LASTEXITCODE -ne 0 -or $null -eq $output) {
        return @()
    }
    return @($output | ForEach-Object { ($_ -replace "`0", '').Trim() } | Where-Object { $_ -ne '' })
}

function Install-Ubuntu {
    Write-Host ''
    Write-Host 'Building the mod needs Ubuntu, a free Linux system from Microsoft that runs inside Windows (WSL).'
    $answer = Read-Host 'Install it now? Windows will ask for administrator permission. (Y/N)'
    if ($answer -notmatch '^[Yy]') {
        Exit-WithError 'Ubuntu was not installed, so the mod cannot be built.'
    }
    Start-Process -FilePath $Wsl -ArgumentList '--install', '-d', 'Ubuntu' -Verb RunAs -Wait
    Write-Host ''
    Write-Host 'Next steps:' -ForegroundColor Yellow
    Write-Host '  1. If Windows asks you to restart, restart your PC.'
    Write-Host '  2. An Ubuntu window opens (or open "Ubuntu" from the Start menu) and asks you to create a'
    Write-Host '     username and password. Pick anything you like; you will need the password once during the build.'
    Write-Host '  3. Close the Ubuntu window and double-click Build-Windows.bat again.'
    exit 0
}

function Select-Rom {
    $roms = @(Get-ChildItem -Path $RomDir -File -ErrorAction SilentlyContinue |
            Where-Object { $_.Extension -match '^\.(z64|n64|v64)$' })
    if ($roms.Count -eq 1) {
        return $roms[0].FullName
    }

    Write-Host 'Select your Majora''s Mask (US) ROM in the window that opens.'
    Add-Type -AssemblyName System.Windows.Forms
    $dialog = New-Object System.Windows.Forms.OpenFileDialog
    $dialog.Title = 'Select your Majora''s Mask (US) ROM'
    $dialog.Filter = 'N64 ROM (*.z64;*.n64;*.v64)|*.z64;*.n64;*.v64|All files (*.*)|*.*'
    if (Test-Path $RomDir) {
        $dialog.InitialDirectory = $RomDir
    }
    # An invisible topmost window keeps the dialog in front of the console
    $owner = New-Object System.Windows.Forms.Form
    $owner.TopMost = $true
    $result = $dialog.ShowDialog($owner)
    $owner.Dispose()
    if ($result -ne [System.Windows.Forms.DialogResult]::OK) {
        Exit-WithError 'No ROM was selected.'
    }
    return $dialog.FileName
}

function ConvertTo-WslPath([string]$Distro, [string]$Path) {
    $converted = & $Wsl -d $Distro -e wslpath -a $Path
    if ($LASTEXITCODE -ne 0 -or $null -eq $converted) {
        Exit-WithError "Could not access '$Path' from Ubuntu."
    }
    return ($converted | Select-Object -First 1).Trim()
}

Write-Host 'Majora''s Mask mod kit - ROM builder' -ForegroundColor Green

# 1. WSL and Ubuntu
if (-not (Test-Path $Wsl)) {
    Exit-WithError 'This needs Windows 10 (version 2004 or newer) or Windows 11.'
}

$distro = Get-WslDistros | Where-Object { $_ -match '^(Ubuntu|Debian)' } | Select-Object -First 1
if ($null -eq $distro) {
    Install-Ubuntu
}

& $Wsl -d $distro -e true 2>$null
if ($LASTEXITCODE -ne 0) {
    Exit-WithError "$distro is installed but not set up yet. Open '$distro' from the Start menu once, create a username and password, close it, and run Build-Windows.bat again."
}
Write-Step "Using $distro"

# 2. ROM
$romPath = Select-Rom
Write-Step "ROM: $romPath"

# 3. Build inside Ubuntu
$modWsl = ConvertTo-WslPath $distro $ModDir
$romWsl = ConvertTo-WslPath $distro $romPath

# Run a copy of the Linux-side script with Unix line endings, whatever happened to the file on the Windows side
$script = (Get-Content -Raw -Path (Join-Path $PSScriptRoot 'wsl-build.sh')) -replace "`r", ''
$scriptCopy = Join-Path $env:TEMP 'mm-mod-wsl-build.sh'
[System.IO.File]::WriteAllText($scriptCopy, $script, (New-Object System.Text.UTF8Encoding($false)))
$scriptWsl = ConvertTo-WslPath $distro $scriptCopy

Write-Step 'Building (the first build takes 10-30 minutes)'
& $Wsl -d $distro -e bash $scriptWsl $modWsl $romWsl
$status = $LASTEXITCODE
Remove-Item -Path $scriptCopy -ErrorAction SilentlyContinue

if ($status -ne 0) {
    Exit-WithError "The build did not finish. The details are in $OutDir\build-log.txt"
}

# Remember the ROM for next time
if ((Split-Path -Parent $romPath) -ne $RomDir) {
    New-Item -ItemType Directory -Force -Path $RomDir | Out-Null
    Copy-Item -Path $romPath -Destination $RomDir -ErrorAction SilentlyContinue
}

Write-Host ''
Write-Host "Done! Your modded ROM is $OutDir\mm-mod.z64" -ForegroundColor Green
Start-Process explorer.exe $OutDir
