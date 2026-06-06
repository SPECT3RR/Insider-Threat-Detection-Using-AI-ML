from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

import models
from auth import get_current_user
from database import get_db
from services.live_collector import DEFAULT_INTERVAL_SECONDS, live_log_collector

router = APIRouter(prefix="/live-logs", tags=["live-logs"])


class StartLiveLogsRequest(BaseModel):
    intervalSeconds: int = Field(
        default=DEFAULT_INTERVAL_SECONDS, ge=5, le=3600
    )


@router.get("/status")
async def live_logs_status(
    current_user: models.User = Depends(get_current_user),
):
    return live_log_collector.status()


@router.post("/start")
async def start_live_logs(
    body: StartLiveLogsRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    started = live_log_collector.start(body.intervalSeconds)
    if started:
        db.add(
            models.AuditLog(
                action="LIVE_MONITOR_STARTED",
                user_id=current_user.id,
                details=(
                    f"Live host log monitoring started with "
                    f"{body.intervalSeconds}-second batches"
                ),
                ip_address=request.client.host if request.client else None,
                created_at=datetime.utcnow(),
            )
        )
        db.commit()
    return live_log_collector.status()


@router.post("/stop")
async def stop_live_logs(
    request: Request,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    stopped = live_log_collector.stop()
    if stopped:
        db.add(
            models.AuditLog(
                action="LIVE_MONITOR_STOPPED",
                user_id=current_user.id,
                details="Live host log monitoring stopped",
                ip_address=request.client.host if request.client else None,
                created_at=datetime.utcnow(),
            )
        )
        db.commit()
    return live_log_collector.status()
