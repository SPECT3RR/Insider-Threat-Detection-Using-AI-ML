$ErrorActionPreference = "Stop"

$workspace = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $workspace "artifacts\api-server\backend"
$python = Join-Path $workspace ".venv\Scripts\python.exe"
$localDirectory = Join-Path $workspace ".local"
$databasePath = (Join-Path $localDirectory "insiderguard.db").Replace("\", "/")

if (-not (Test-Path $python)) {
  throw "Python environment not found at $python"
}

New-Item -ItemType Directory -Force -Path $localDirectory | Out-Null

if (-not $env:DATABASE_URL) {
  $env:DATABASE_URL = "sqlite:///$databasePath"
}
if (-not $env:SESSION_SECRET) {
  $env:SESSION_SECRET = "insiderguard-local-development-secret"
}
if (-not $env:LIVE_LOGS_AUTO_START) {
  $env:LIVE_LOGS_AUTO_START = "true"
}
if (-not $env:LIVE_LOG_BATCH_SECONDS) {
  $env:LIVE_LOG_BATCH_SECONDS = "30"
}

Set-Location $backend
& $python -m uvicorn main:app --host 127.0.0.1 --port 8080
