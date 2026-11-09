<#
.SYNOPSIS
    Build TypoGrammar Translate for Windows: tests, PyInstaller bundle, Inno Setup installer.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
    powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1 -OutDir C:\build -SkipTests

.NOTES
    Requires Python 3.12 (64-bit) and Inno Setup 6 (ISCC.exe). Creates a virtual
    environment in <OutDir>\venv unless -Python points at an existing interpreter.
#>
[CmdletBinding()]
param(
    [string]$OutDir = (Join-Path $PSScriptRoot "..\build-output"),
    [string]$Python = "",
    [switch]$SkipTests,
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$OutDir = (Resolve-Path $OutDir).Path

function Invoke-Checked([string]$Exe, [string[]]$Arguments) {
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $Exe $($Arguments -join ' ')" }
}

# 1. Python environment -------------------------------------------------------
if (-not $Python) {
    $venv = Join-Path $OutDir "venv"
    if (-not (Test-Path (Join-Path $venv "Scripts\python.exe"))) {
        $base = (Get-Command py -ErrorAction SilentlyContinue)
        if ($base) { Invoke-Checked "py" @("-3.12", "-m", "venv", $venv) }
        else { Invoke-Checked "python" @("-m", "venv", $venv) }
    }
    $Python = Join-Path $venv "Scripts\python.exe"
    Invoke-Checked $Python @("-m", "pip", "install", "--upgrade", "pip")
    Invoke-Checked $Python @("-m", "pip", "install", "-r", (Join-Path $Root "requirements-dev.txt"))
    Invoke-Checked $Python @("-m", "pip", "install", "--no-deps", "-r", (Join-Path $Root "requirements-argos.txt"))
}
$ver = & $Python -c "import sys; print('%d.%d' % sys.version_info[:2])"
if ($ver -ne "3.12") { throw "Python 3.12 is required (found $ver)." }

# 2. Lint and tests -------------------------------------------------------------
Push-Location $Root
try {
    Invoke-Checked $Python @("-m", "ruff", "check", "src", "tests", "scripts")
    if (-not $SkipTests) {
        Invoke-Checked $Python @("-m", "pytest", "-q")
    }

    # 3. License bundle + PyInstaller -------------------------------------------
    Invoke-Checked $Python @("scripts\collect_licenses.py")
    $work = Join-Path $OutDir "pyinstaller-work"
    $dist = Join-Path $OutDir "dist"
    Invoke-Checked $Python @("-m", "PyInstaller", "installer\typogrammar_translate.spec", "--noconfirm",
        "--clean", "--workpath", $work, "--distpath", $dist)
    $exe = Join-Path $dist "TypoGrammarTranslate\TypoGrammarTranslate.exe"
    if (-not (Test-Path $exe)) { throw "PyInstaller output not found: $exe" }
    Write-Host "Application bundle: $(Split-Path $exe)"

    # 4. Inno Setup ---------------------------------------------------------------
    if (-not $SkipInstaller) {
        $iscc = @(
            (Get-Command iscc -ErrorAction SilentlyContinue).Source,
            "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
            "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
            "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
        ) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
        if (-not $iscc) { throw "Inno Setup 6 (ISCC.exe) not found. Install it or pass -SkipInstaller." }
        $installerOut = Join-Path $OutDir "installer"
        Invoke-Checked $iscc @("/Qp", "/DSourceDir=$dist\TypoGrammarTranslate", "/DOutputDir=$installerOut",
            "installer\typogrammar_translate.iss")
        Get-ChildItem $installerOut -Filter *.exe | ForEach-Object {
            $hash = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower()
            "$hash  $($_.Name)" | Out-File -Encoding ascii (Join-Path $installerOut "$($_.Name).sha256")
            Write-Host "Installer: $($_.FullName)"
            Write-Host "SHA-256:   $hash"
        }
    }
}
finally {
    Pop-Location
}
