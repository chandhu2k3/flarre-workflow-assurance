$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $ProjectRoot "backend"
$Frontend = Join-Path $ProjectRoot "frontend"
$Python = Join-Path $Backend ".venv\Scripts\python.exe"
$PreviousLocation = Get-Location

try {
    Set-Location $ProjectRoot

    if (-not (Test-Path (Join-Path $ProjectRoot ".env"))) {
        Copy-Item (Join-Path $ProjectRoot ".env.example") (Join-Path $ProjectRoot ".env")
        Write-Host "Created .env from .env.example (local demo defaults)."
    }

    docker info 1>$null 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "Docker Desktop is not running. Start it, then run this script again."
    }

    Write-Host "Starting PostgreSQL..."
    docker compose up -d db | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not start the PostgreSQL container." }
    $healthy = $false
    for ($i = 0; $i -lt 30; $i++) {
        $health = docker inspect --format "{{.State.Health.Status}}" flarre-assurance-db 2>$null
        if ($health -eq "healthy") { $healthy = $true; break }
        Start-Sleep -Seconds 1
    }
    if (-not $healthy) { throw "PostgreSQL did not become healthy in time." }

    if (-not (Test-Path $Python)) {
        Write-Host "Creating backend virtual environment..."
        python -m venv (Join-Path $Backend ".venv")
        if ($LASTEXITCODE -ne 0) { throw "Could not create the backend virtual environment." }
    }

    Write-Host "Installing backend dependencies..."
    & $Python -m pip install --quiet --upgrade pip
    & $Python -m pip install --quiet -r (Join-Path $Backend "requirements-dev.txt")

    Write-Host "Applying database migrations and seed data..."
    Set-Location $Backend
    & $Python -m alembic upgrade head
    & $Python -m app.seed

    Write-Host "Installing and building the frontend..."
    Set-Location $Frontend
    if (Test-Path (Join-Path $Frontend "package-lock.json")) {
        npm ci --no-audit --no-fund
    } else {
        npm install --no-audit --no-fund
    }
    npm run build

    Set-Location $Backend
    Write-Host "Running backend tests..."
    & $Python -m pytest -q

    Write-Host ""
    Write-Host "Setup complete."
    Write-Host "Start the app with:  ./scripts/dev.ps1"
    Write-Host "Then open:           http://127.0.0.1:8000"
}
finally {
    Set-Location $PreviousLocation
}
