param([switch]$ApiOnly, [switch]$OpenBrowser)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:PYTHONIOENCODING = 'utf-8'
$atlasUrl = 'http://127.0.0.1:5173'
if ($OpenBrowser -and !$ApiOnly) {
    $atlasReady = $false
    try {
        $atlasReady = (Invoke-RestMethod "$atlasUrl/api/health" -TimeoutSec 2).status -eq 'ok' -and
            (Invoke-WebRequest "$atlasUrl/" -TimeoutSec 2).Content -match '<title>VastuVidya'
    } catch {}
    if ($atlasReady) {
        Start-Process "$atlasUrl/"
        return
    }
}
if (!(Test-Path '.venv/Scripts/python.exe')) {
    python -m venv .venv
    if ($LASTEXITCODE) { throw 'Could not create the Python environment.' }
}
$pythonExe = (Resolve-Path '.venv/Scripts/python.exe').Path
& $pythonExe -c 'import fastapi, uvicorn, psycopg, openpyxl, sklearn, httpx'
if ($LASTEXITCODE) {
    & $pythonExe -m pip install -r backend/requirements.txt
    if ($LASTEXITCODE) { throw 'Could not install API dependencies.' }
}
if (!$ApiOnly -and !(Test-Path 'node_modules/vite/bin/vite.js')) {
    npm.cmd ci
    if ($LASTEXITCODE) { throw 'Could not install frontend dependencies.' }
}
& (Join-Path $PSScriptRoot 'start-database.ps1')
& $pythonExe -m scripts.local_setup
if ($LASTEXITCODE) { throw 'Could not initialize the application database.' }
$apiReady = $false
try { $apiReady = (Invoke-RestMethod 'http://127.0.0.1:8000/api/health' -TimeoutSec 2).status -eq 'ok' } catch {}
if (!$apiReady) {
    Start-Process -FilePath $pythonExe -ArgumentList '-m','uvicorn','backend.app:app','--host','127.0.0.1','--port','8000' -WorkingDirectory (Get-Location).Path -WindowStyle Hidden -RedirectStandardOutput '.local/api.out.log' -RedirectStandardError '.local/api.err.log'
    for ($try=0; $try -lt 20 -and !$apiReady; $try++) {
        Start-Sleep -Milliseconds 500
        try { $apiReady = (Invoke-RestMethod 'http://127.0.0.1:8000/api/health' -TimeoutSec 1).status -eq 'ok' } catch {}
    }
    if (!$apiReady) { throw 'Could not start the VastuVidya API. See .local/api.err.log.' }
}
if (!$ApiOnly) {
    Write-Host "Atlas: $atlasUrl"
    $viteArgs = @('--strictPort')
    if ($OpenBrowser) { $viteArgs += '--open' }
    npm.cmd run dev -- @viteArgs
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}

