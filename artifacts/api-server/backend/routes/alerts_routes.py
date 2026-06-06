from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime
from pydantic import BaseModel
from database import get_db
import models
from auth import get_current_user
from services.time_utils import utc_isoformat

router = APIRouter(prefix="/alerts", tags=["alerts"])


class ReviewRequest(BaseModel):
    status: str
    notes: Optional[str] = None


def alert_to_dict(alert: models.Alert) -> dict:
    return {
        "id": alert.id,
        "title": alert.title,
        "description": alert.description,
        "severity": alert.severity,
        "status": alert.status,
        "riskScore": alert.risk_score,
        "confidence": alert.confidence,
        "username": alert.username,
        "eventTemplate": alert.event_template,
        "rawEvent": alert.raw_event,
        "normalizedEvent": alert.normalized_event,
        "createdAt": utc_isoformat(alert.created_at) if alert.created_at else None,
        "reviewedAt": utc_isoformat(alert.reviewed_at) if alert.reviewed_at else None,
    }


@router.get("")
async def list_alerts(
    severity: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    query = db.query(models.Alert)
    if severity:
        query = query.filter(models.Alert.severity == severity)
    if status:
        query = query.filter(models.Alert.status == status)
    total = query.count()
    alerts = query.order_by(models.Alert.created_at.desc()).offset(offset).limit(limit).all()
    return {
        "alerts": [alert_to_dict(a) for a in alerts],
        "total": total,
    }


@router.get("/{alert_id}")
async def get_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    alert = db.query(models.Alert).filter(models.Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    timeline = []
    timeline.append({
        "timestamp": utc_isoformat(alert.created_at),
        "action": "Alert Created",
        "details": f"Alert generated with severity {alert.severity}",
    })
    if alert.reviewed_at:
        timeline.append({
            "timestamp": utc_isoformat(alert.reviewed_at),
            "action": f"Status Changed to {alert.status}",
            "details": alert.notes or "Status updated by analyst",
        })

    detail = alert_to_dict(alert)
    detail["timeline"] = timeline
    return detail


@router.patch("/{alert_id}/review")
async def review_alert(
    alert_id: int,
    body: ReviewRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    alert = db.query(models.Alert).filter(models.Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    if body.status not in ["reviewed", "closed"]:
        raise HTTPException(status_code=400, detail="Status must be 'reviewed' or 'closed'")

    alert.status = body.status
    alert.reviewed_at = datetime.utcnow()
    alert.reviewed_by = current_user.id
    if body.notes:
        alert.notes = body.notes
    db.commit()
    db.refresh(alert)

    audit = models.AuditLog(
        action="ALERT_REVIEWED",
        user_id=current_user.id,
        details=f"Alert {alert_id} marked as {body.status}",
        ip_address=request.client.host if request.client else None,
    )
    db.add(audit)
    db.commit()

    return alert_to_dict(alert)
