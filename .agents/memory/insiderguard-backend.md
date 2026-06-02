---
name: InsiderGuard backend setup
description: FastAPI backend replaces Node.js api-server; key setup details for running and configuring it
---

The API server artifact now runs Python FastAPI (not Node.js Express).

**Run command**: `bash /home/runner/workspace/artifacts/api-server/backend/start.sh`
- Must use absolute path in artifact.toml — relative paths fail because the workflow does not run from the workspace root.

**Why:** The project uses XGBoost + scikit-learn for ML inference, which requires native Python libraries incompatible with Node.js.

**How to apply:** Any change to the API server's run config must use the absolute path `/home/runner/workspace/artifacts/api-server/backend/...`.

**Python packages installed:** fastapi, uvicorn, sqlalchemy, psycopg2-binary, python-jose, passlib[argon2], argon2-cffi, python-multipart, pandas, numpy, xgboost, scikit-learn, pycryptodome, python-dotenv, alembic.

**ML model warning:** scikit-learn version mismatch (1.6.1 pickle vs 1.5.2 installed) causes InconsistentVersionWarning at startup — models still load and function. Rule-based scoring is the fallback.

**All routes mount under /api** via FastAPI's `root_path="/api"` setting.
