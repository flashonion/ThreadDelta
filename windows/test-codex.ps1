# Test dependency only. The distributed assistant never downloads or starts Codex.
$ErrorActionPreference = 'Stop'
if (!$env:GITHUB_ACTIONS -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {
    throw 'This test requires a disposable GitHub-hosted runner.'
}
$Exe = Join-Path $env:RUNNER_TEMP 'td-codex.exe'
$Url = 'https://github.com/openai/codex/releases/download/rust-v0.180.0/codex-x86_64-pc-windows-msvc.exe'
$Expected = '1ced3037c27ab68bd7e53e7ef5801293fea743ec7474b6318d2788c8d0bbf9a2'
try {
    curl.exe --fail --location --silent --show-error --retry 2 --max-time 120 --output $Exe $Url
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -Algorithm SHA256 $Exe).Hash -ne $Expected) {
        throw 'Could not verify the pinned Windows Codex CLI.'
    }
    $env:PYTHONUTF8 = '1'
    & $Exe --version
    if ($LASTEXITCODE) { throw 'The pinned CLI did not start.' }
    python -B tests/windows_lab.py
    if ($LASTEXITCODE) { throw 'Windows app-server integration failed.' }
    python -B tests/multiproject_lab.py
    if ($LASTEXITCODE) { throw 'Multi-project restart and undo failed.' }
} finally {
    Remove-Item -LiteralPath $Exe -Force -ErrorAction SilentlyContinue
}
