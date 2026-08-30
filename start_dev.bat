@echo off
echo ===================================================
echo Starting ControlPlane.ai (Backend + Frontend)
echo ===================================================

echo Starting Backend on http://localhost:8000 ...
start "ControlPlane Backend" cmd /k "cd backend && call venv\Scripts\activate.bat && uvicorn app.main:app --reload --port 8000"

echo Starting Frontend on http://localhost:5173 ...
start "ControlPlane Frontend" cmd /k "cd frontend && npm run dev"

echo.
echo ControlPlane.ai is starting up!
echo Backend:  http://localhost:8000
echo Frontend: http://localhost:5173
echo API Docs: http://localhost:8000/docs
echo ===================================================
