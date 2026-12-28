param(
    [string]$PythonPath = "python",
    [string]$DatabaseEnvFile = "",
    [string]$ProviderEnvFile = "",
    [switch]$Restart
)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location -LiteralPath $root
$native = Join-Path $root "data/processed/phase3-postgres"
$logs = Join-Path $root "data/processed/local-portfolio"
New-Item -ItemType Directory -Force $logs | Out-Null
if (-not $DatabaseEnvFile) { $DatabaseEnvFile = Join-Path $native "local.env" }
if (Test-Path -LiteralPath $DatabaseEnvFile) {
    foreach ($line in Get-Content -LiteralPath $DatabaseEnvFile) {
        if ($line -match '^\s*(STP_DATABASE_URL)=(.*)$') {
            [Environment]::SetEnvironmentVariable($Matches[1],$Matches[2],"Process")
        }
    }
}
if (-not $env:STP_DATABASE_URL) { throw "Configure the restricted STP_DATABASE_URL before starting." }
if ($ProviderEnvFile) {
    foreach ($line in Get-Content -LiteralPath $ProviderEnvFile) {
        if ($line -match '^\s*(APOLLO_API_KEY|CLAY_API_KEY|GROQ_API_KEY|OPENAI_API_KEY|STP_AI_PROVIDER|STP_AI_MODEL|CLAY_COMPANY_ROUTINE_ID)=(.*)$') {
            [Environment]::SetEnvironmentVariable($Matches[1],$Matches[2].Trim().Trim('"').Trim("'"),"Process")
        }
    }
}
$dependencyPath = Join-Path $root ".deps"
if (Test-Path -LiteralPath $dependencyPath) {
    $env:PYTHONPATH = if ($env:PYTHONPATH) { "$dependencyPath;$env:PYTHONPATH" } else { $dependencyPath }
}
$python = (Get-Command $PythonPath -ErrorAction Stop).Source
& $python -c "import os; from backend.local_portfolio import require_loopback_dsn; require_loopback_dsn(os.environ['STP_DATABASE_URL'])"
if ($LASTEXITCODE -ne 0) { throw "The local delivery requires a loopback database connection." }
$ctl = Join-Path $native "pgsql/bin/pg_ctl.exe"
$cluster = Join-Path $native "cluster"
if ((Test-Path -LiteralPath $ctl) -and (Test-Path -LiteralPath $cluster)) {
    & $ctl status -D $cluster | Out-Null
    if ($LASTEXITCODE -eq 3) {
        & $ctl start -D $cluster -l (Join-Path $native "server.log") -o "-h 127.0.0.1 -p 55432" -w
        if ($LASTEXITCODE -ne 0) { throw "Local PostgreSQL startup failed." }
    } elseif ($LASTEXITCODE -ne 0) { throw "Unable to determine local PostgreSQL status." }
}
$listener = @(Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue)
if ($listener.Count) {
    if ($listener.Count -ne 1 -or $listener[0].LocalAddress -ne "127.0.0.1") {
        throw "Port 8000 has a listener outside the expected local application boundary."
    }
    $health = Invoke-RestMethod "http://127.0.0.1:8000/health/live" -TimeoutSec 5
    if ($health.service -ne "signal-to-pipeline") { throw "Port 8000 is occupied by a different service." }
    if ($Restart) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener[0].OwningProcess)"
        if ($process.CommandLine -notmatch 'uvicorn.*backend\.main:app') {
            throw "Could not identify the existing Signal to Pipeline server process."
        }
        Stop-Process -Id $listener[0].OwningProcess
        for ($i=0; $i -lt 20; $i++) {
            if (-not (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue)) { break }
            Start-Sleep -Milliseconds 250
        }
    } else {
        $ready = Invoke-RestMethod "http://127.0.0.1:8000/health/ready" -TimeoutSec 5
        $schema = Invoke-RestMethod "http://127.0.0.1:8000/openapi.json" -TimeoutSec 5
        if ($schema.paths.PSObject.Properties.Name -notcontains "/mcp") { throw "The local application needs a restart to load MCP." }
        Write-Output "Local application ready: http://127.0.0.1:8000/crm/"
        return
    }
}
$server = Start-Process -FilePath $python -ArgumentList "-m","uvicorn","backend.main:app","--host","127.0.0.1","--port","8000" -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs "api-output.log") -RedirectStandardError (Join-Path $logs "api-error.log") -Environment @{STP_MIGRATION_DATABASE_URL=$null;STP_RUNTIME_PASSWORD=$null}
for ($i=0; $i -lt 45; $i++) {
    if ($server.HasExited) { throw "Local API exited. See the private local API logs." }
    try {
        $ready = Invoke-RestMethod "http://127.0.0.1:8000/health/ready" -TimeoutSec 2
        if ($ready.status -eq "ready") {
            $schema = Invoke-RestMethod "http://127.0.0.1:8000/openapi.json" -TimeoutSec 5
            if ($schema.paths.PSObject.Properties.Name -contains "/mcp") {
                Write-Output "Local application ready: http://127.0.0.1:8000/crm/"
                Write-Output "MCP endpoint: http://127.0.0.1:8000/mcp"
                return
            }
        }
    } catch { Start-Sleep -Seconds 1 }
}
throw "Local API did not become ready. See the private local API logs."
