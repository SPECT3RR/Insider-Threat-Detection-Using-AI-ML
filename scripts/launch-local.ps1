$ErrorActionPreference = "Stop"

$workspace = Split-Path -Parent $PSScriptRoot
$stateDirectory = Join-Path $workspace ".local\state"
New-Item -ItemType Directory -Force -Path $stateDirectory | Out-Null

$backend = Start-Process `
  -FilePath "powershell.exe" `
  -ArgumentList "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $PSScriptRoot "run-backend-local.ps1") `
  -WorkingDirectory $workspace `
  -WindowStyle Hidden `
  -RedirectStandardOutput (Join-Path $stateDirectory "backend.out.log") `
  -RedirectStandardError (Join-Path $stateDirectory "backend.err.log") `
  -PassThru

$frontend = Start-Process `
  -FilePath "powershell.exe" `
  -ArgumentList "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $PSScriptRoot "run-frontend-local.ps1") `
  -WorkingDirectory $workspace `
  -WindowStyle Hidden `
  -RedirectStandardOutput (Join-Path $stateDirectory "frontend.out.log") `
  -RedirectStandardError (Join-Path $stateDirectory "frontend.err.log") `
  -PassThru

@{
  backend = $backend.Id
  frontend = $frontend.Id
} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $stateDirectory "local-run-pids.json")

Write-Output "Backend runner PID: $($backend.Id)"
Write-Output "Frontend runner PID: $($frontend.Id)"
