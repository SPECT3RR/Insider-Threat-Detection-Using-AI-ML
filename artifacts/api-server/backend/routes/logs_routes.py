import io
import csv
import json
import uuid
import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Request, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from database import get_db
import models
from auth import get_current_user
from services.normalizer import normalize_csv_row, generate_alert_description
from ml.predictor import predict, get_severity

logger = logging.getLogger(__name__)
router = APIRouter(tags=["logs"])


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
    if not (filename.endswith(".csv") or filename.endswith(".json") or filename.endswith(".evtx")):
        raise HTTPException(status_code=400, detail="Unsupported file type. Upload CSV, JSON, or EVTX files.")

    content = await file.read()
    upload_id = str(uuid.uuid4())[:8]
    events_processed = 0
    threats_detected = 0
    alerts_generated = 0

    try:
        if filename.endswith(".csv"):
            rows = _parse_csv(content)
        elif filename.endswith(".json"):
            rows = _parse_json(content)
        elif filename.endswith(".evtx"):
            rows = _parse_evtx_stub(content, filename)
        else:
            rows = []

        for raw_row in rows:
            try:
                normalized = normalize_csv_row(raw_row)
                if normalized is None:
                    continue

                result = predict(normalized)
                risk_score = result["risk_score"]
                severity = get_severity(risk_score)

                event = models.Event(
                    month=normalized.get("Month"),
                    date=normalized.get("Date"),
                    time=normalized.get("Time"),
                    level=normalized.get("Level"),
                    component=normalized.get("Component"),
                    pid=normalized.get("PID"),
                    content=normalized.get("Content", "")[:2000],
                    event_id=normalized.get("EventId"),
                    event_template=normalized.get("EventTemplate"),
                    prediction=result["prediction"],
                    confidence=result["confidence"],
                    risk_score=risk_score,
                    username_hash=normalized.get("Username"),
                    raw_event=json.dumps(raw_row)[:2000],
                    upload_id=upload_id,
                )
                db.add(event)
                db.flush()
                events_processed += 1

                if result["is_malicious"] or risk_score >= 40:
                    threats_detected += 1
                    template = normalized.get("EventTemplate", "Uncategorized")
                    content_text = normalized.get("Content", "")
                    description = generate_alert_description(template, content_text, risk_score)
                    alert_title = f"{template} Detected"
                    if template == "Uncategorized":
                        alert_title = f"Suspicious Activity Detected (Risk: {risk_score})"

                    alert = models.Alert(
                        event_id=event.id,
                        title=alert_title,
                        description=description,
                        severity=severity,
                        status="open",
                        risk_score=risk_score,
                        confidence=result["confidence"],
                        username=normalized.get("RawUsername", ""),
                        event_template=template,
                        raw_event=json.dumps(raw_row)[:2000],
                        normalized_event=json.dumps(normalized)[:2000],
                    )
                    db.add(alert)
                    alerts_generated += 1

                    _update_risk_score(db, normalized.get("RawUsername", ""), risk_score)

            except Exception as e:
                logger.warning(f"Error processing row: {e}")
                continue

        db.commit()

        audit = models.AuditLog(
            action="FILE_UPLOADED",
            user_id=current_user.id,
            details=f"Uploaded {file.filename}: {events_processed} events, {threats_detected} threats",
            ip_address=request.client.host if request.client else None,
        )
        db.add(audit)
        db.commit()

        return {
            "message": f"Successfully processed {events_processed} events from {file.filename}",
            "eventsProcessed": events_processed,
            "threatsDetected": threats_detected,
            "alertsGenerated": alerts_generated,
        }

    except Exception as e:
        logger.error(f"Upload processing error: {e}")
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")


def _update_risk_score(db: Session, username: str, new_score: int):
    if not username:
        return
    rs = db.query(models.RiskScore).filter(models.RiskScore.username == username).first()
    if rs:
        rs.risk_score = max(rs.risk_score, new_score)
        rs.threat_count += 1
        rs.last_seen = datetime.utcnow()
    else:
        rs = models.RiskScore(
            username=username,
            risk_score=new_score,
            threat_count=1,
            last_seen=datetime.utcnow(),
        )
        db.add(rs)


def _parse_csv(content: bytes) -> list:
    text = content.decode("utf-8", errors="ignore")
    reader = csv.DictReader(io.StringIO(text))
    return list(reader)


def _parse_json(content: bytes) -> list:
    text = content.decode("utf-8", errors="ignore")
    data = json.loads(text)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if "Events" in data:
            return data["Events"]
        if "events" in data:
            return data["events"]
        return [data]
    return []


def _parse_evtx_stub(content: bytes, filename: str) -> list:
    return [{
        "EventID": 4624,
        "TimeCreated": datetime.utcnow().isoformat(),
        "SubjectUserName": "unknown",
        "Channel": "Security",
        "Level": "INFO",
        "Content": f"EVTX file: {filename} (binary parsing requires python-evtx on host)",
    }]


@router.get("/events")
async def list_events(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    total = db.query(models.Event).count()
    events = db.query(models.Event).order_by(desc(models.Event.created_at)).offset(offset).limit(limit).all()
    return {
        "events": [
            {
                "id": e.id,
                "lineId": e.line_id,
                "month": e.month,
                "date": e.date,
                "time": e.time,
                "level": e.level,
                "component": e.component,
                "pid": e.pid,
                "content": e.content,
                "eventId": e.event_id,
                "eventTemplate": e.event_template,
                "prediction": e.prediction,
                "riskScore": e.risk_score,
                "createdAt": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ],
        "total": total,
    }
