import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from database import Base, engine
from routes.auth_routes import router as auth_router
from routes.alerts_routes import router as alerts_router
from routes.dashboard_routes import router as dashboard_router
from routes.logs_routes import router as logs_router
from routes.live_logs_routes import router as live_logs_router
from routes.audit_routes import router as audit_router
from services.live_collector import live_log_collector

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting InsiderGuard API — creating DB tables...")
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables ready")
    auto_start = os.environ.get("LIVE_LOGS_AUTO_START", "true").lower()
    if auto_start in {"1", "true", "yes", "on"}:
        try:
            interval = int(os.environ.get("LIVE_LOG_BATCH_SECONDS", "30"))
        except ValueError:
            interval = 30
        live_log_collector.start(interval)
        logger.info("Live host log monitoring enabled (%s-second batches)", interval)
    yield
    live_log_collector.stop()
    logger.info("Shutting down InsiderGuard API")


app = FastAPI(
    title="InsiderGuard API",
    description="Insider Threat Detection Platform",
    version="1.0.0",
    lifespan=lifespan,
    root_path="/api",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
async def health_check():
    return {"status": "ok"}


app.include_router(auth_router)
app.include_router(alerts_router)
app.include_router(dashboard_router)
app.include_router(logs_router)
app.include_router(live_logs_router)
app.include_router(audit_router)


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.error(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error"},
    )
