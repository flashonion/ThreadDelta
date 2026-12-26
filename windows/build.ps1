# Run from a fresh Windows x64 environment with Python 3.12 and Tk.
param([switch]$CheckInputsOnly)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$AppName = 'ThreadDelta-Windows-x64'
$Base = python -c "import sys,struct,tkinter; assert struct.calcsize('P')==8 and sys.version_info[:2]==(3,12); print(sys.base_prefix)"
if ($LASTEXITCODE) { throw 'A 64-bit Python 3.12 with Tk is required.' }
# Include the licenses with the standalone application.
$Notices = @('LICENSE', "$Base/LICENSE.txt", 'windows/TCL-LICENSE.txt', 'windows/TK-LICENSE.txt')
$Bundle = @()
foreach ($File in $Notices) {
    if (!(Test-Path -LiteralPath $File -PathType Leaf) -or !(Get-Item -LiteralPath $File).Length) {
        if ($env:GITHUB_ACTIONS) { Write-Host "::error title=Missing Windows distribution notice::Cannot bundle $File" }
        throw "Missing notice $File"
    }
    $Parent = Split-Path (Split-Path (Resolve-Path $File)) -Leaf
    $Bundle += @('--add-data', "${File}:licenses/$Parent")
}
if ($CheckInputsOnly) {
    Write-Host "Windows license notices located and checked."
    return
}
python -m pip install --only-binary=:all: --require-hashes -r windows/requirements.txt
if ($LASTEXITCODE) { throw 'Build dependency check failed.' }

python -m PyInstaller --clean --noconfirm --onefile --windowed --noupx --name $AppName --icon assets/threaddelta.ico --version-file windows/version.txt --add-data 'assets/threaddelta.ico:assets' @Bundle recovery_gui.py
if ($LASTEXITCODE) { throw 'Windows build failed.' }

# Start only the completed EXE from a separate path with no Python on PATH.
$Exe = Join-Path (Resolve-Path dist) "$AppName.exe"
$TempDir = Join-Path ([IO.Path]::GetTempPath()) ("ThreadDelta check " + [guid]::NewGuid())
New-Item -ItemType Directory -Path $TempDir | Out-Null
$Copy = Join-Path $TempDir "$AppName.exe"
Copy-Item $Exe $Copy
$PrevPath = $env:PATH
try {
    $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
    $Program = Start-Process -FilePath $Copy -ArgumentList '--self-test' -WorkingDirectory $TempDir -PassThru
    if (!$Program.WaitForExit(90000)) {
        $Program.Kill($true)
        throw 'Frozen GUI check timed out.'
    }
    if ($Program.ExitCode -ne 0) { throw "Frozen GUI check failed ($($Program.ExitCode))" }
} finally {
    $env:PATH = $PrevPath
    Remove-Item -LiteralPath $Copy -Force
    Remove-Item -LiteralPath $TempDir
}
$Hash = (Get-FileHash -Algorithm SHA256 $Exe).Hash.ToLowerInvariant()
"$Hash  $AppName.exe" | Set-Content -Encoding ascii dist/SHA256SUMS.txt
Write-Host "Standalone EXE passed both 39-chat scenarios, including missing project creation, verification and undo."
Write-Host "SHA256 $Hash"
