param(
  [ValidateSet("normal", "malicious", "mixed")]
  [string]$Scenario = "mixed",

  [ValidateRange(1, 100)]
  [int]$Count = 5
)

$ErrorActionPreference = "Stop"

$normalMessages = @(
  "InsiderGuard test: application health check completed successfully",
  "InsiderGuard test: user session started normally",
  "InsiderGuard test: scheduled backup completed successfully",
  "InsiderGuard test: configuration file read completed",
  "InsiderGuard test: service heartbeat received"
)

$suspiciousMessages = @(
  "InsiderGuard test: powershell.exe encoded command simulation command=encoded-powershell",
  "InsiderGuard test: special privileges assigned to test-insider",
  "InsiderGuard test: failed password for test-insider from 10.10.10.50",
  "InsiderGuard test: unauthorized local user account creation simulation",
  "InsiderGuard test: member added to the local Administrators group"
)

function Write-TestEvent {
  param(
    [string]$Message,
    [int]$EventId,
    [ValidateSet("INFORMATION", "WARNING", "ERROR")]
    [string]$Type
  )

  & eventcreate.exe `
    /L APPLICATION `
    /T $Type `
    /SO InsiderGuardTest `
    /ID $EventId `
    /D $Message | Out-Null

  if ($LASTEXITCODE -ne 0) {
    throw "Windows rejected the Event Log write. Run PowerShell as Administrator."
  }
}

for ($iteration = 0; $iteration -lt $Count; $iteration++) {
  if ($Scenario -in @("normal", "mixed")) {
    Write-TestEvent `
      -Message "$($normalMessages[$iteration % $normalMessages.Count]) batch=$iteration" `
      -EventId (100 + ($iteration % 5)) `
      -Type "INFORMATION"
  }

  if ($Scenario -in @("malicious", "mixed")) {
    Write-TestEvent `
      -Message "$($suspiciousMessages[$iteration % $suspiciousMessages.Count]) batch=$iteration" `
      -EventId (200 + ($iteration % 5)) `
      -Type "WARNING"
  }
}

$eventsCreated = if ($Scenario -eq "mixed") { $Count * 2 } else { $Count }
Write-Output "Created $eventsCreated $Scenario messages in Windows Application logs."
Write-Output "They will appear after the next 30-second collector batch."
