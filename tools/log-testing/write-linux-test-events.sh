#!/usr/bin/env bash
set -euo pipefail

scenario="${1:-mixed}"
count="${2:-5}"

if [[ ! "$scenario" =~ ^(normal|malicious|mixed)$ ]]; then
  echo "Usage: $0 [normal|malicious|mixed] [count]" >&2
  exit 1
fi

normal_messages=(
  "InsiderGuard test: application health check completed successfully"
  "InsiderGuard test: user session started normally"
  "InsiderGuard test: scheduled backup completed successfully"
  "InsiderGuard test: configuration file read completed"
  "InsiderGuard test: service heartbeat received"
)

suspicious_messages=(
  "InsiderGuard test: command=powershell encoded payload simulation"
  "InsiderGuard test: sudo privilege escalation simulation euid=0 user=test-insider"
  "InsiderGuard test: failed password for test-insider from 10.10.10.50"
  "InsiderGuard test: unauthorized user account creation simulation"
  "InsiderGuard test: member added to privileged administrators group"
)

for ((i = 0; i < count; i++)); do
  if [[ "$scenario" == "normal" || "$scenario" == "mixed" ]]; then
    logger -p user.info -t InsiderGuardTest \
      "${normal_messages[$((i % ${#normal_messages[@]}))]} batch=$i"
  fi

  if [[ "$scenario" == "malicious" || "$scenario" == "mixed" ]]; then
    logger -p user.warning -t InsiderGuardTest \
      "${suspicious_messages[$((i % ${#suspicious_messages[@]}))]} batch=$i"
  fi
done

echo "Created test messages in syslog/journald."
echo "They will appear after the next 30-second collector batch."
