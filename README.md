# Insider Threat Detection Using AI/ML

InsiderGuard is a full-stack security monitoring application that collects raw
Windows or Linux host logs, normalizes them into the schema expected by the
included ML model, scores events in batches, stores alerts and risk scores, and
updates a web dashboard.

## Main Features

- Live Windows Event Log collection from Security, System, and Application
- Live Linux collection from audit, authentication, syslog, or journald
- Configurable 30-second runtime batches
- Raw-to-model normalization for Windows and Linux records
- XGBoost and TF-IDF inference with rule-based fallback scoring
- Alert generation, user risk rankings, event history, and audit trail
- JSON, CSV, and basic EVTX upload support
- UTC API timestamps with correct browser-local display
- Separate, optional log-testing utilities

## Processing Flow

```text
Windows Event Log / Linux logs / uploaded file
                    |
                    v
             Raw event collector
                    |
                    v
          Platform normalization
                    |
                    v
       Model-compatible event schema
                    |
                    v
        Batch prediction and scoring
                    |
                    v
      Events, alerts, and risk scores
                    |
                    v
          Auto-refreshing dashboard
```

The live collector starts at the newest available record. It does not import
the entire historical operating-system log. New records are collected and
processed every 30 seconds by default.

## Technology

- Frontend: React, TypeScript, Vite, Tailwind CSS, TanStack Query
- Backend: FastAPI, SQLAlchemy, Python
- ML: XGBoost, scikit-learn TF-IDF, NumPy
- Local database: SQLite
- Production database support: PostgreSQL through `DATABASE_URL`

## Repository Layout

```text
artifacts/api-server/backend/       FastAPI API, collector, normalizer, model
artifacts/insider-guard/            React dashboard
lib/                                Generated API clients and shared packages
scripts/                            Local Windows run helpers
tools/log-testing/                  Optional standalone testing utilities
attached_assets/                    Original project and model assets
```

## Prerequisites

### Windows

- Windows 10 or Windows 11
- PowerShell 5.1 or newer
- Python 3.11 or 3.12
- Node.js 20 or newer
- pnpm through Corepack
- Git for Windows
- Administrator PowerShell for Security Event Log access

### Linux

- Python 3.11 or 3.12
- Node.js 20 or newer
- pnpm through Corepack
- Permission to read the selected log files or systemd journal

## Windows Quick Start

Clone the repository:

```powershell
git clone https://github.com/SPECT3RR/Insider-Threat-Detection-Using-AI-ML.git
Set-Location Insider-Threat-Detection-Using-AI-ML
```

Install frontend dependencies:

```powershell
corepack enable
pnpm install
```

Create the Python environment and install backend dependencies:

```powershell
py -3.12 -m venv .venv
& .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r .\artifacts\api-server\backend\requirements.txt
```

Start both services in the background:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\launch-local.ps1
```

Open:

```text
http://127.0.0.1:25551
```

The API runs at `http://127.0.0.1:8080`.

On a fresh database, use the Register page to create the first account. Use a
password of at least eight characters.

### Run in separate terminals

Backend:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run-backend-local.ps1
```

Frontend:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run-frontend-local.ps1
```

The Windows helper stores the local SQLite database in
`.local\insiderguard.db`. The `.local` directory is ignored by Git.

## Windows Security Log Access

Run the backend from an Administrator PowerShell session to read the Windows
Security channel. Without elevation, System and Application may still work,
but the dashboard will report an access error for Security.

Enable useful audit categories in Administrator PowerShell:

```powershell
auditpol /set /subcategory:"Logon" /success:enable /failure:enable
auditpol /set /subcategory:"Process Creation" /success:enable
auditpol /set /subcategory:"User Account Management" /success:enable /failure:enable
auditpol /set /subcategory:"Security Group Management" /success:enable /failure:enable
```

Common genuine Windows events include:

| Event ID | Meaning |
| --- | --- |
| 4624 | Successful login |
| 4625 | Failed login |
| 4672 | Special privileges assigned |
| 4688 | Process created |
| 4720 | User account created |
| 4726 | User account deleted |
| 4732 | Member added to a local security group |
| 4698 | Scheduled task created |
| 7036 | Service state changed |
| 7045 | Service installed |

## Linux Start

Install dependencies:

```bash
corepack enable
pnpm install

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r artifacts/api-server/backend/requirements.txt
mkdir -p .local
```

Start the API:

```bash
export DATABASE_URL="sqlite:///$(pwd)/.local/insiderguard.db"
export SESSION_SECRET="replace-with-a-long-random-value"
export LIVE_LOGS_AUTO_START="true"
export LIVE_LOG_BATCH_SECONDS="30"

cd artifacts/api-server/backend
../../../.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8080
```

In another terminal, start the frontend:

```bash
export PORT=25551
export BASE_PATH=/
export API_PROXY_TARGET=http://127.0.0.1:8080
pnpm --filter @workspace/insider-guard dev
```

The Linux collector checks these sources:

```text
/var/log/audit/audit.log
/var/log/auth.log
/var/log/secure
/var/log/syslog
/var/log/messages
journald
```

Override file sources with a comma-separated list:

```bash
export LIVE_LOG_PATHS="/var/log/audit/audit.log,/var/log/auth.log"
```

The backend process must have permission to read the selected files or
journal. Prefer group-based read access over running the entire service as
root.

## Runtime Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | Required outside Windows helper | SQLAlchemy connection |
| `SESSION_SECRET` | Development fallback | JWT signing secret |
| `LIVE_LOGS_AUTO_START` | `true` | Start monitoring with the API |
| `LIVE_LOG_BATCH_SECONDS` | `30` | Collection interval |
| `WINDOWS_EVENT_CHANNELS` | `Security,System,Application` | Windows channels |
| `LIVE_LOG_PATHS` | Standard Linux paths | Linux file sources |
| `API_PROXY_TARGET` | `http://127.0.0.1:8080` | Vite API proxy |
| `PORT` | Required by Vite | Frontend port |
| `BASE_PATH` | Required by Vite | Frontend base URL |

Set a strong, private `SESSION_SECRET` in any deployed environment.

## Testing

Create an account in the application before using authenticated API tests.

### 1. Direct API test

This generates raw JSON records and uploads them through `/logs/upload`. It
tests normalization, model inference, persistence, alerts, and dashboard
updates. It does not test the live OS collector.

```powershell
.\tools\log-testing\populate-api-test-logs.ps1 `
  -Scenario mixed `
  -Count 5 `
  -Email "your-account@example.com" `
  -Password "your-password"
```

Available scenarios are `normal`, `malicious`, and `mixed`.

### 2. Full Windows live-collector test

Open Administrator PowerShell and run:

```powershell
.\tools\log-testing\write-windows-test-events.ps1 `
  -Scenario mixed `
  -Count 5
```

This writes clearly labeled entries to the real Windows Application Event Log.
The live collector reads them during the next 30-second batch. This tests the
complete path from Windows Event Log to dashboard.

### 3. Full Linux live-collector test

```bash
chmod +x tools/log-testing/write-linux-test-events.sh
./tools/log-testing/write-linux-test-events.sh mixed 5
```

The script writes through `logger`, so entries reach syslog or journald before
the collector processes them.

### Test-data safety

The malicious scenario contains suspicious-looking messages only. It does not
run malware, steal credentials, create persistence, or make destructive system
changes. Use an isolated VM for broader security testing.

## Testing Genuine Windows Activity

Windows itself creates real audit records when monitored actions occur. In a
disposable VM, safe examples include:

- Entering an incorrect password for a dedicated test account
- Logging in and out of a test account
- Starting PowerShell or Command Prompt after process auditing is enabled
- Creating and deleting a temporary local test user
- Adding and removing that test user from a local test group
- Starting and stopping a harmless test service

These are genuine operating-system events. The model classifies their
patterns; a detection is not proof that an attack occurred and still requires
analyst review.

## API Endpoints

Important authenticated endpoints:

```text
GET    /live-logs/status
POST   /live-logs/start
POST   /live-logs/stop
POST   /logs/upload
GET    /events
GET    /alerts
GET    /dashboard
GET    /dashboard/activity
GET    /dashboard/threat-trend
DELETE /logs/all
```

Health check:

```text
GET /healthz
```

When using the Vite frontend proxy, prefix API calls with `/api`.

## Normalized Model Schema

Raw Windows and Linux entries are converted to:

```text
Month
Date
Time
Level
Component
PID
Content
EventId
EventTemplate
Username
RawUsername
```

The model processes the batch in one vectorized call. Events, generated alerts,
and per-user risk scores are committed together.

## Troubleshooting

### Security channel shows access denied

Start the backend from Administrator PowerShell. Confirm Security auditing is
enabled with:

```powershell
auditpol /get /category:*
```

### Dashboard has no new records

- Confirm Live System Logs shows `Running`.
- Wait at least one complete batch interval.
- Generate a new event after the collector starts.
- Check the source list and source errors in Log Ingestion.
- Confirm the backend is running on port 8080.

### Times appear incorrect

The API stores and returns ingestion timestamps as UTC with an explicit `Z`.
The browser converts them to the viewer's local timezone. Raw Windows event
normalization preserves the event's source-local month, date, and time.

### Frontend cannot reach the API

Confirm:

```text
Frontend: http://127.0.0.1:25551
Backend:  http://127.0.0.1:8080/healthz
```

The Vite proxy removes `/api` before forwarding requests to FastAPI.

### Model cannot load

Confirm these files exist:

```text
artifacts/api-server/backend/ml/models/xgboost_model.pkl
artifacts/api-server/backend/ml/models/tfidf_vectorizer.pkl
```

If model loading fails, the backend logs a warning and uses rule-based scoring.

## Security Notes

- Do not commit production databases, access tokens, or environment secrets.
- Do not expose the development server directly to the internet.
- Replace the development JWT secret before deployment.
- Restrict registration and CORS before production use.
- Run real attack simulations only in isolated, disposable lab systems.

## License

No license has been added yet. Add an appropriate license before distributing
or accepting external contributions.
