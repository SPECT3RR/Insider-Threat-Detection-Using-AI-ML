$ErrorActionPreference = "Stop"

$workspace = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $workspace "artifacts\insider-guard"
$vite = Join-Path $frontend "node_modules\vite\bin\vite.js"

if (-not (Test-Path $vite)) {
  throw "Frontend dependencies are not installed."
}

$env:PORT = "25551"
$env:BASE_PATH = "/"
$env:API_PROXY_TARGET = "http://127.0.0.1:8080"

Set-Location $frontend
& node $vite --config vite.config.ts --host 127.0.0.1
