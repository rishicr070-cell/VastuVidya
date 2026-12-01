$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$pgBin = Join-Path (Get-Location) '.local/pg/node_modules/@embedded-postgres/windows-x64/native/bin'
if (!(Test-Path (Join-Path $pgBin 'initdb.exe'))) {
    npm.cmd install --prefix .local/pg '@embedded-postgres/windows-x64@17.12.0-beta.19'
    if ($LASTEXITCODE) { throw 'PostgreSQL package installation failed.' }
}
$pgData = Join-Path (Get-Location) '.local/db'
$pgLog = Join-Path (Get-Location) '.local/postgres.log'
if (!(Test-Path (Join-Path $pgData 'PG_VERSION'))) {
    & (Join-Path $pgBin 'initdb.exe') -D $pgData -U vastu -A trust -E UTF8 --no-locale
    if ($LASTEXITCODE) { throw 'PostgreSQL initialization failed.' }
}
& (Join-Path $pgBin 'pg_ctl.exe') status -D $pgData | Out-Null
if ($LASTEXITCODE) {
    $arguments = "start -D `"$pgData`" -l `"$pgLog`" -o `"-p 55432 -h 127.0.0.1`" -w"
    $started = Start-Process -FilePath (Join-Path $pgBin 'pg_ctl.exe') -ArgumentList $arguments -WindowStyle Hidden -PassThru
    if (!$started.WaitForExit(35000) -or $started.ExitCode) { throw 'PostgreSQL failed to start. See .local/postgres.log.' }
}

