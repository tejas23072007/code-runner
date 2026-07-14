# Code Runner - Startup Script
# Run this script to start both the backend and frontend

$ErrorActionPreference = "Stop"

Write-Host "=" * 60 -ForegroundColor Cyan
Write-Host "  Code Runner - Startup" -ForegroundColor Cyan
Write-Host "=" * 60 -ForegroundColor Cyan
Write-Host ""

# Check Docker
Write-Host "[1/4] Checking Docker..." -ForegroundColor Yellow
try {
    $dockerInfo = docker info 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  WARNING: Docker is not running." -ForegroundColor Red
        Write-Host "  Please start Docker Desktop and unpause it, then re-run this script." -ForegroundColor Red
        Write-Host "  (The frontend will start, but code execution will fail without Docker.)" -ForegroundColor Red
    } else {
        Write-Host "  Docker is running." -ForegroundColor Green
    }
}
catch {
    Write-Host "  Docker not found. Install Docker Desktop from https://www.docker.com" -ForegroundColor Red
}

# Build Docker sandbox image
Write-Host ""
Write-Host "[2/4] Building Docker sandbox image..." -ForegroundColor Yellow
Push-Location "docker\sandbox"
docker build -t code-runner .
Pop-Location
Write-Host "  Docker image 'code-runner' ready." -ForegroundColor Green

# Install pip deps
Write-Host ""
Write-Host "[3/4] Installing Python dependencies..." -ForegroundColor Yellow
pip install -r backend\requirements.txt --quiet
Write-Host "  Python dependencies installed." -ForegroundColor Green

# Install npm deps
Write-Host ""
Write-Host "[4/4] Installing Node.js dependencies..." -ForegroundColor Yellow
Push-Location "frontend"
npm install --silent
Pop-Location
Write-Host "  Node.js dependencies installed." -ForegroundColor Green

Write-Host ""
Write-Host "=" * 60 -ForegroundColor Cyan
Write-Host "  Starting services..." -ForegroundColor Cyan
Write-Host "=" * 60 -ForegroundColor Cyan
Write-Host ""

# Start backend
Write-Host "Starting backend on http://localhost:8000" -ForegroundColor Yellow
$backendJob = Start-Job -ScriptBlock {
    Set-Location $using:PWD\backend
    uvicorn main:app --host 0.0.0.0 --port 8000 --loop asyncio
}

Start-Sleep 2

# Start frontend
Write-Host "Starting frontend on http://localhost:5173" -ForegroundColor Yellow
$frontendJob = Start-Job -ScriptBlock {
    Set-Location $using:PWD\frontend
    npm run dev
}

Write-Host ""
Write-Host "Both services starting in background jobs." -ForegroundColor Green
Write-Host "Open http://localhost:5173 in your browser." -ForegroundColor Green
Write-Host ""
Write-Host "To stop, run: Stop-Job $($backendJob.Id), $($frontendJob.Id) | Remove-Job" -ForegroundColor Yellow
Write-Host "To check status: Get-Job | Select-Object Id, State, Command" -ForegroundColor Yellow
Write-Host "To see logs: Receive-Job -Id <id>" -ForegroundColor Yellow
