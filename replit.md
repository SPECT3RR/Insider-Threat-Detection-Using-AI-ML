# InsiderGuard

Insider Threat Detection Platform — a full-stack SOC dashboard that ingests Windows event logs, runs XGBoost/TF-IDF ML inference, and surfaces alerts, risk scores, and investigation workflows for security analysts.

## Run & Operate

- API server starts automatically via the "artifacts/api-server: API Server" workflow
- Frontend starts automatically via the "artifacts/insider-guard: web" workflow
- `pnpm --filter @workspace/insider-guard run typecheck` — typecheck the frontend

## Stack

- **Frontend**: React + Vite, TailwindCSS v4, dark SOC theme, Recharts, wouter routing
- **Backend**: Python FastAPI (uvicorn), PostgreSQL + SQLAlchemy ORM
- **Auth**: JWT (python-jose) + Argon2 password hashing (passlib)
- **ML**: XGBoost classifier + TF-IDF vectorizer loaded from `.pkl` files at startup
- **API contract**: OpenAPI spec → Orval codegen → React Query hooks

## Where things live

- `artifacts/insider-guard/` — React+Vite frontend
- `artifacts/api-server/backend/` — FastAPI backend (Python)
- `artifacts/api-server/backend/ml/models/` — pre-trained ML model files (.pkl)
- `lib/api-client-react/` — generated hooks + Zod schemas (from OpenAPI spec)
- `artifacts/api-server/backend/routes/` — FastAPI route files
- `artifacts/api-server/backend/services/normalizer.py` — Windows event normalization engine

## Architecture decisions

- **Python FastAPI replaces the original Node.js Express API server** — to support XGBoost/scikit-learn ML inference natively
- **JWT stored in localStorage as `"insider_guard_token"`** — injected via `setAuthTokenGetter` in `lib/api-client-react`
- **Usernames are SHA-256 hashed before storage in event records** — privacy-by-design
- **Risk score 0–100 drives severity**: critical ≥80, high ≥60, medium ≥40, low <40
- **ML model falls back to rule-based scoring** if XGBoost prediction fails (unknown labels, version mismatches)
- **FastAPI mounts all routes under `/api`** via `root_path="/api"` — matching the reverse proxy path

## Product

- **Login/Register** — JWT auth with role selection (admin/analyst)
- **Dashboard** — Stats cards, 14-day threat trend line chart, severity pie chart, user risk rankings, recent activity feed
- **Alerts** — Filterable table by severity/status; click to investigate
- **Investigation** — ML prediction details (risk score, confidence), raw/normalized event JSON, timeline, review actions
- **Upload Logs** — Drag-and-drop CSV/JSON/EVTX upload with progress bar; ML analysis on upload
- **Events Log** — Paginated table of all processed events with prediction labels
- **Audit Trail** — Complete action log (logins, uploads, reviews)
- **Settings** — User info, security posture, data retention info

## User preferences

_Populate as you build — explicit user instructions worth remembering across sessions._

## Gotchas

- FastAPI dev server starts via `bash /home/runner/workspace/artifacts/api-server/backend/start.sh` — installs pip deps then launches uvicorn with `--reload`
- The ML models use scikit-learn 1.6.1 pickles but the installed version is 1.5.2 — this causes InconsistentVersionWarning but the models still load and work (rule-based fallback handles edge cases)
- Do NOT call hooks inside render props passed to wouter `<Route>` — always extract into named components
- Run `pnpm --filter @workspace/api-spec run codegen` after any OpenAPI spec change to regenerate hooks

## Pointers

- See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details
