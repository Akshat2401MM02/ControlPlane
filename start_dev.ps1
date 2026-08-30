# PowerShell startup script for ControlPlane.ai
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "Starting ControlPlane.ai (Backend + Frontend)" -ForegroundColor Cyan
Write-Host "===================================================" -ForegroundColor Cyan

$backendPath = Join-Path $PSScriptRoot "backend"
$frontendPath = Join-Path $PSScriptRoot "frontend"

Write-Host "Launching Backend on http://localhost:8000 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$backendPath'; .\venv\Scripts\Activate.ps1; uvicorn app.main:app --reload --port 8000"

Write-Host "Launching Frontend on http://localhost:5173 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$frontendPath'; npm run dev"

Write-Host "`nControlPlane.ai is starting up!" -ForegroundColor Yellow
Write-Host "  Backend API:  http://localhost:8000"
Write-Host "  Swagger Docs: http://localhost:8000/docs"
Write-Host "  Frontend App: http://localhost:5173"
Write-Host "===================================================" -ForegroundColor Cyan
