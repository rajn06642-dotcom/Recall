$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location "$Root\frontend"

if (-not (Test-Path "node_modules")) {
    Write-Host "Installing frontend dependencies (npm ci)..."
    npm ci
}

if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
    Copy-Item ".env.example" ".env"
}

Write-Host "Starting Knowledge Plus frontend on http://localhost:5173 ..."
npm run dev -- --port 5173
