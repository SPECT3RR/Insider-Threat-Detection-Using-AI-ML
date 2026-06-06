# Log Testing Tools

These utilities are optional test tools and are not used by the application at
runtime.

- `populate-api-test-logs.ps1` sends raw test records through the upload API.
  It tests normalization, model inference, persistence, alerts, and dashboard
  updates, but does not test the operating-system collector.
- `write-windows-test-events.ps1` writes clearly labeled test messages to the
  Windows Application Event Log. It tests the full live collection path.
- `write-linux-test-events.sh` writes clearly labeled messages through
  `logger`, allowing the Linux file or journald collector to process them.

Use these tools only on a development machine or disposable VM. The
"malicious" scenario is suspicious-looking test data; it does not execute
malware or destructive commands.

See the root `README.md` for commands and prerequisites.
