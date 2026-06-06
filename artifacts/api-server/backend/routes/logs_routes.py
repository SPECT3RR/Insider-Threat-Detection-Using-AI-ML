import csv
import io
import json
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from sqlalchemy import desc
from sqlalchemy.orm import Session

import models
from auth import get_current_user
from database import get_db
from services.ingestion import ingest_raw_events
from services.time_utils import utc_isoformat

logger = logging.getLogger(__name__)
router = APIRouter(tags=["logs"])

MAX_ROWS = 5000


@router.post("/logs/upload")
async def upload_logs(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    filename = file.filename.lower()
    if not filename.endswith((".csv", ".json", ".evtx")):
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Upload CSV, JSON, or EVTX files.",
        )

    content = await file.read()
    try:
        if filename.endswith(".csv"):
            raw_rows = _parse_csv(content)
        elif filename.endswith(".json"):
            raw_rows = _parse_json(content)
        else:
            raw_rows = _parse_evtx_stub(filename)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse file: {exc}")

    if not raw_rows:
        raise HTTPException(
            status_code=400, detail="File is empty or could not be parsed."
        )

    truncated = len(raw_rows) > MAX_ROWS
    try:
        result = ingest_raw_events(
            db,
            raw_rows,
            source=f"upload-{file.filename}",
            max_rows=MAX_ROWS,
        )
    except Exception as exc:
        logger.exception("Uploaded log batch failed")
        raise HTTPException(status_code=500, detail=f"Log processing failed: {exc}")

    if not result["eventsProcessed"]:
        raise HTTPException(
            status_code=400, detail="No processable events found in the file."
        )

    db.add(
        models.AuditLog(
            action="FILE_UPLOADED",
            user_id=current_user.id,
            details=(
                f"Uploaded {file.filename}: {result['eventsProcessed']} events, "
                f"{result['threatsDetected']} threats"
            ),
            ip_address=request.client.host if request.client else None,
            created_at=datetime.utcnow(),
        )
    )
    db.commit()

    message = f"Processed {result['eventsProcessed']} events from {file.filename}"
    if truncated:
        message += f" (capped at {MAX_ROWS} rows - full file had more)"

    return {
        "message": message,
        "eventsProcessed": result["eventsProcessed"],
        "threatsDetected": result["threatsDetected"],
        "alertsGenerated": result["alertsGenerated"],
    }


def _parse_csv(content: bytes) -> list:
    text = content.decode("utf-8", errors="ignore")
    return list(csv.DictReader(io.StringIO(text)))


def _parse_json(content: bytes) -> list:
    text = content.decode("utf-8", errors="ignore")
    data = json.loads(text)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return data.get("Events", data.get("events", [data]))
    return []


def _parse_evtx_stub(filename: str) -> list:
    return [
        {
            "EventID": 0,
            "TimeCreated": datetime.utcnow().isoformat(),
            "SubjectUserName": "unknown",
            "Channel": "Security",
            "Level": "INFO",
            "Message": (
                f"EVTX: {filename} "
                "(install python-evtx for complete offline EVTX parsing)"
            ),
        }
    ]


@router.delete("/logs/all")
async def clear_all_data(
    request: Request,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Delete all events, alerts, and risk scores. Audit logs are preserved."""
    alert_count = db.query(models.Alert).count()
    event_count = db.query(models.Event).count()
    db.query(models.Alert).delete()
    db.query(models.RiskScore).delete()
    db.query(models.Event).delete()
    db.commit()

    db.add(
        models.AuditLog(
            action="DATA_CLEARED",
            user_id=current_user.id,
            details=(
                f"All data cleared by {current_user.username}: "
                f"{event_count} events, {alert_count} alerts deleted"
            ),
            ip_address=request.client.host if request.client else None,
            created_at=datetime.utcnow(),
        )
    )
    db.commit()

    return {
        "message": f"Cleared {event_count} events and {alert_count} alerts",
        "eventsDeleted": event_count,
        "alertsDeleted": alert_count,
    }


@router.get("/events")
async def list_events(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    total = db.query(models.Event).count()
    events = (
        db.query(models.Event)
        .order_by(desc(models.Event.created_at))
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "events": [
            {
                "id": event.id,
                "lineId": event.line_id,
                "month": event.month,
                "date": event.date,
                "time": event.time,
                "level": event.level,
                "component": event.component,
                "pid": event.pid,
                "content": event.content,
                "eventId": event.event_id,
                "eventTemplate": event.event_template,
                "prediction": event.prediction,
                "riskScore": event.risk_score,
                "createdAt": (
                    utc_isoformat(event.created_at) if event.created_at else None
                ),
            }
            for event in events
        ],
        "total": total,
    }
