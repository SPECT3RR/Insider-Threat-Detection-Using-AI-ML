import io
import csv
import json
import uuid
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Request, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from database import get_db
import models
from auth import get_current_user
from services.normalizer import normalize_csv_row, generate_alert_description
from ml.predictor import predict_batch, get_severity

logger = logging.getLogger(__name__)
router = APIRouter(tags=["logs"])

# Row limit to keep response times under ~10 seconds even for large files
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
    if not (filename.endswith(".csv") or filename.endswith(".json") or filename.endswith(".evtx")):
        raise HTTPException(status_code=400, detail="Unsupported file type. Upload CSV, JSON, or EVTX files.")

    content = await file.read()
    upload_id = str(uuid.uuid4())[:8]

    # ── Parse raw rows ──────────────────────────────────────────────────────────
    try:
        if filename.endswith(".csv"):
            raw_rows = _parse_csv(content)
        elif filename.endswith(".json"):
            raw_rows = _parse_json(content)
        else:
            raw_rows = _parse_evtx_stub(content, filename)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not parse file: {e}")

    if not raw_rows:
        raise HTTPException(status_code=400, detail="File is empty or could not be parsed.")

    # Cap rows so we never time out
    truncated = len(raw_rows) > MAX_ROWS
    raw_rows = raw_rows[:MAX_ROWS]

    # ── Normalise all rows (pure Python, fast) ──────────────────────────────────
    normalized_rows: List[Optional[Dict[str, Any]]] = []
    valid_raw: List[Dict[str, Any]] = []
    for row in raw_rows:
        try:
            n = normalize_csv_row(row)
            if n is not None:
                normalized_rows.append(n)
                valid_raw.append(row)
        except Exception:
            pass

    if not normalized_rows:
        raise HTTPException(status_code=400, detail="No processable events found in the file.")

    # ── Batch ML inference (one pass for all rows) ──────────────────────────────
    try:
        ml_results = predict_batch(normalized_rows)
    except Exception as e:
        logger.error(f"Batch prediction failed: {e}")
        raise HTTPException(status_code=500, detail="ML inference failed")

    # ── Bulk insert events ──────────────────────────────────────────────────────
    now = datetime.utcnow()
    event_mappings = []
    for i, (norm, result) in enumerate(zip(normalized_rows, ml_results)):
        raw_json = json.dumps(valid_raw[i])[:2000]
        event_mappings.append({
            "month": norm.get("Month"),
            "date": norm.get("Date"),
            "time": norm.get("Time"),
            "level": norm.get("Level"),
            "component": norm.get("Component"),
            "pid": norm.get("PID"),
            "content": norm.get("Content", "")[:2000],
            "event_id": norm.get("EventId"),
            "event_template": norm.get("EventTemplate"),
            "prediction": result["prediction"],
            "confidence": result["confidence"],
            "risk_score": result["risk_score"],
            "username_hash": norm.get("Username"),
            "raw_event": raw_json,
            "upload_id": upload_id,
            "created_at": now,
        })

    db.bulk_insert_mappings(models.Event, event_mappings)
    db.flush()

    # Fetch the inserted event IDs back so alerts can reference them
    inserted_events = (
        db.query(models.Event.id, models.Event.risk_score, models.Event.event_template,
                 models.Event.confidence, models.Event.prediction, models.Event.username_hash)
        .filter(models.Event.upload_id == upload_id)
        .order_by(models.Event.id)
        .all()
    )

    # ── Generate alerts for threat events (bulk) ────────────────────────────────
    alert_mappings = []
    risk_updates: Dict[str, int] = {}  # username -> max risk score

    for i, ev in enumerate(inserted_events):
        result = ml_results[i] if i < len(ml_results) else None
        if result is None:
            continue
        norm = normalized_rows[i] if i < len(normalized_rows) else {}
        raw = valid_raw[i] if i < len(valid_raw) else {}

        if result["is_malicious"] or ev.risk_score >= 40:
            template = norm.get("EventTemplate", "Uncategorized")
            raw_username = norm.get("RawUsername", "")
            description = generate_alert_description(template, norm.get("Content", ""), ev.risk_score)
            severity = get_severity(ev.risk_score)

            alert_mappings.append({
                "event_id": ev.id,
                "title": f"{template} Detected" if template != "Uncategorized" else f"Suspicious Activity (Risk: {ev.risk_score})",
                "description": description,
                "severity": severity,
                "status": "open",
                "risk_score": ev.risk_score,
                "confidence": result["confidence"],
                "username": raw_username,
                "event_template": template,
                "raw_event": json.dumps(raw)[:2000],
                "normalized_event": json.dumps(norm)[:2000],
                "created_at": now,
            })

            if raw_username:
                prev = risk_updates.get(raw_username, 0)
                risk_updates[raw_username] = max(prev, ev.risk_score)

    if alert_mappings:
        db.bulk_insert_mappings(models.Alert, alert_mappings)

    # ── Update per-user risk scores ─────────────────────────────────────────────
    for username, max_risk in risk_updates.items():
        rs = db.query(models.RiskScore).filter(models.RiskScore.username == username).first()
        if rs:
            rs.risk_score = max(rs.risk_score, max_risk)
            rs.threat_count += 1
            rs.last_seen = now
        else:
            db.add(models.RiskScore(username=username, risk_score=max_risk, threat_count=1, last_seen=now))

    db.commit()

    # Audit log
    threats_detected = sum(1 for r in ml_results if r["is_malicious"])
    alerts_generated = len(alert_mappings)
    db.add(models.AuditLog(
        action="FILE_UPLOADED",
        user_id=current_user.id,
        details=f"Uploaded {file.filename}: {len(normalized_rows)} events, {threats_detected} threats",
        ip_address=request.client.host if request.client else None,
        created_at=now,
    ))
    db.commit()

    msg = f"Processed {len(normalized_rows)} events from {file.filename}"
    if truncated:
        msg += f" (capped at {MAX_ROWS} rows — full file had more)"

    return {
        "message": msg,
        "eventsProcessed": len(normalized_rows),
        "threatsDetected": threats_detected,
        "alertsGenerated": alerts_generated,
    }


# ── Parsers ─────────────────────────────────────────────────────────────────────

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
        return data.get("Events", data.get("events", [data]))
    return []


def _parse_evtx_stub(content: bytes, filename: str) -> list:
    return [{
        "EventID": 4624,
        "TimeCreated": datetime.utcnow().isoformat(),
        "SubjectUserName": "unknown",
        "Channel": "Security",
        "Level": "INFO",
        "Content": f"EVTX: {filename} (install python-evtx for full parsing)",
    }]


# ── Clear all data ──────────────────────────────────────────────────────────────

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

    db.add(models.AuditLog(
        action="DATA_CLEARED",
        user_id=current_user.id,
        details=f"All data cleared by {current_user.username}: {event_count} events, {alert_count} alerts deleted",
        ip_address=request.client.host if request.client else None,
        created_at=datetime.utcnow(),
    ))
    db.commit()

    return {"message": f"Cleared {event_count} events and {alert_count} alerts", "eventsDeleted": event_count, "alertsDeleted": alert_count}


# ── Events list ─────────────────────────────────────────────────────────────────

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
