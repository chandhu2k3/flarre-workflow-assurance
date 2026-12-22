param(
    [switch]$KeepScreenshots
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $ProjectRoot "backend"
$Python = Join-Path $Backend ".venv\Scripts\python.exe"
$PreviousLocation = Get-Location

try {
    Write-Host "Resetting the local demo database (synthetic data only)..."
    Set-Location $ProjectRoot
    docker compose up -d db | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not start the PostgreSQL container." }

    for ($i = 0; $i -lt 20; $i++) {
        $health = docker inspect --format "{{.State.Health.Status}}" flarre-assurance-db 2>$null
        if ($health -eq "healthy") { break }
        Start-Sleep -Seconds 1
    }

    docker exec flarre-assurance-db psql -U flarre -d flarre_assurance -q -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;" | Out-Null
    Set-Location $Backend
    & $Python -m alembic upgrade head | Out-Null
    & $Python -m app.seed | Out-Null

    Write-Host "Demo database reset and seeded."
    if (-not $KeepScreenshots) {
        Write-Host "Screenshots are kept. Restart the API if it was running, then run 'node scripts/e2e_demo.mjs' from frontend/ to regenerate them."
    }
}
finally {
    Set-Location $PreviousLocation
}
