param(
  [ValidateSet("normal", "malicious", "mixed")]
  [string]$Scenario = "mixed",

  [ValidateRange(1, 100)]
  [int]$Count = 5,

  [string]$BaseUrl = "http://127.0.0.1:25551/api",

  [Parameter(Mandatory = $true)]
  [string]$Email,

  [Parameter(Mandatory = $true)]
  [string]$Password
)

$ErrorActionPreference = "Stop"

$normalEvents = @(
  @{ EventID = 7036; Level = "Information"; Message = "Test: application service entered the running state normally" },
  @{ EventID = 1000; Level = "Information"; Message = "Test: application health check completed successfully" },
  @{ EventID = 1001; Level = "Information"; Message = "Test: scheduled backup completed successfully" },
  @{ EventID = 1002; Level = "Information"; Message = "Test: configuration file read completed normally" },
  @{ EventID = 1003; Level = "Information"; Message = "Test: service heartbeat received" }
)

$suspiciousEvents = @(
  @{
    EventID = 4688
    Level = "Warning"
    SubjectUserName = "test-insider"
    NewProcessName = "powershell.exe"
    NewProcessId = "4321"
    Message = "Test: powershell.exe encoded command simulation command=encoded-powershell"
  },
  @{ EventID = 4672; Level = "Warning"; SubjectUserName = "test-insider"; Message = "Test: special privileges assigned to a new logon" },
  @{ EventID = 4625; Level = "Error"; SubjectUserName = "test-insider"; Message = "Test: failed password for test-insider from 10.10.10.50" },
  @{ EventID = 4720; Level = "Warning"; SubjectUserName = "test-insider"; Message = "Test: unauthorized local user account creation simulation" },
  @{ EventID = 4732; Level = "Warning"; SubjectUserName = "test-insider"; Message = "Test: member added to the local Administrators group" }
)

$events = [System.Collections.Generic.List[object]]::new()
for ($iteration = 0; $iteration -lt $Count; $iteration++) {
  if ($Scenario -in @("normal", "mixed")) {
    $event = @{} + $normalEvents[$iteration % $normalEvents.Count]
    $event.TimeCreated = (Get-Date).ToUniversalTime().ToString("o")
    $event.Channel = "Application"
    $event.ProviderName = "InsiderGuardTest"
    $event.Message += " batch=$iteration"
    $events.Add($event)
  }

  if ($Scenario -in @("malicious", "mixed")) {
    $event = @{} + $suspiciousEvents[$iteration % $suspiciousEvents.Count]
    $event.TimeCreated = (Get-Date).ToUniversalTime().ToString("o")
    $event.Channel = "Application"
    $event.ProviderName = "InsiderGuardTest"
    $event.Message += " batch=$iteration"
    $events.Add($event)
  }
}

$loginBody = @{ email = $Email; password = $Password } | ConvertTo-Json
$auth = Invoke-RestMethod `
  -Uri "$BaseUrl/auth/login" `
  -Method Post `
  -ContentType "application/json" `
  -Body $loginBody

$jsonPath = Join-Path $env:TEMP "insiderguard-$Scenario-events.json"
$jsonText = $events | ConvertTo-Json -Depth 6
$utf8WithoutBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($jsonPath, $jsonText, $utf8WithoutBom)

try {
  $response = & curl.exe `
    --silent `
    --show-error `
    -X POST `
    -H "Authorization: Bearer $($auth.token)" `
    -F "file=@$jsonPath;type=application/json" `
    "$BaseUrl/logs/upload"

  if ($LASTEXITCODE -ne 0) {
    throw "Synthetic event upload failed."
  }

  $result = $response | ConvertFrom-Json
  if ($result.detail) {
    throw "Synthetic event upload failed: $($result.detail)"
  }

  Write-Output $result.message
  Write-Output "Threats detected: $($result.threatsDetected)"
  Write-Output "Alerts generated: $($result.alertsGenerated)"
}
finally {
  Remove-Item -LiteralPath $jsonPath -Force -ErrorAction SilentlyContinue
}
