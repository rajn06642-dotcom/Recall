$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating Python virtual environment (.venv)..."
    python -m venv .venv
}

Write-Host "Ensuring backend dependencies are installed..."
& .venv\Scripts\python.exe -m pip install -r backend\requirements.txt --quiet

if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example (edit GEMINI_API_KEY and JWT_SECRET as needed)."
}

Set-Location "$Root\backend"
Write-Host "Starting Knowledge Plus FastAPI backend on http://127.0.0.1:8000 ..."
& "$Root\.venv\Scripts\uvicorn.exe" app.main:app --host 127.0.0.1 --port 8000 --reload
