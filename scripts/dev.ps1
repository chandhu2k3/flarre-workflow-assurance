param(
    [switch]$DevServer
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $ProjectRoot "backend"
$Frontend = Join-Path $ProjectRoot "frontend"
$Python = Join-Path $Backend ".venv\Scripts\python.exe"
$PreviousLocation = Get-Location

try {
    Set-Location $ProjectRoot
    docker compose up -d db | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not start PostgreSQL. Is Docker Desktop running?" }

    if (-not (Test-Path $Python)) {
        throw "Backend environment not found. Run ./scripts/setup.ps1 first."
    }

    if ($DevServer) {
        $api = Start-Process -FilePath $Python -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload" -WorkingDirectory $Backend -PassThru
        Write-Host "API (auto-reload): http://127.0.0.1:8000  |  docs: http://127.0.0.1:8000/docs"
        Write-Host "Starting Vite dev server on http://127.0.0.1:5173 ..."
        try {
            Set-Location $Frontend
            npm run dev
        }
        finally {
            if ($api -and -not $api.HasExited) { Stop-Process -Id $api.Id -Force -ErrorAction SilentlyContinue }
        }
    }
    else {
        if (-not (Test-Path (Join-Path $Frontend "dist\index.html"))) {
            Write-Host "Frontend build not found; building it now..."
            Set-Location $Frontend
            npm install --no-audit --no-fund
            npm run build
        }
        Set-Location $Backend
        Write-Host ""
        Write-Host "Flarre Workflow Assurance is starting."
        Write-Host "App:      http://127.0.0.1:8000"
        Write-Host "API docs: http://127.0.0.1:8000/docs"
        Write-Host "Health:   http://127.0.0.1:8000/health"
        Write-Host "Press Ctrl+C to stop the API. PostgreSQL stays running in Docker."
        Write-Host ""
        & $Python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
    }
}
finally {
    Set-Location $PreviousLocation
}
