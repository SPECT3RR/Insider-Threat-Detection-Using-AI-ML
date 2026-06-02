from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from datetime import datetime, timedelta
from database import get_db
import models
from auth import get_current_user

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
async def get_dashboard(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    total_events = db.query(models.Event).count()
    threats_detected = db.query(models.Event).filter(models.Event.prediction == 1).count()
    open_alerts = db.query(models.Alert).filter(models.Alert.status == "open").count()
    high_risk = db.query(models.Alert).filter(
        models.Alert.severity.in_(["high", "critical"])
    ).count()
    critical = db.query(models.Alert).filter(models.Alert.severity == "critical").count()

    severity_counts = db.query(
        models.Alert.severity, func.count(models.Alert.id)
    ).group_by(models.Alert.severity).all()
    breakdown = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    for severity, count in severity_counts:
        if severity in breakdown:
            breakdown[severity] = count

    return {
        "totalLogsProcessed": total_events,
        "threatsDetected": threats_detected,
        "highRiskAlerts": high_risk,
        "openAlerts": open_alerts,
        "criticalAlerts": critical,
        "severityBreakdown": breakdown,
    }


@router.get("/dashboard/activity")
async def get_recent_activity(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    alerts = db.query(models.Alert).order_by(desc(models.Alert.created_at)).limit(20).all()
    activity = []
    for alert in alerts:
        activity.append({
            "id": alert.id,
            "type": "alert",
            "message": alert.title,
            "severity": alert.severity,
            "createdAt": alert.created_at.isoformat() if alert.created_at else datetime.utcnow().isoformat(),
        })
    return activity


@router.get("/dashboard/threat-trend")
async def get_threat_trend(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    trend = []
    now = datetime.utcnow()
    for i in range(13, -1, -1):
        day = now - timedelta(days=i)
        day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        threats = db.query(models.Event).filter(
            models.Event.prediction == 1,
            models.Event.created_at >= day_start,
            models.Event.created_at < day_end
        ).count()
        normal = db.query(models.Event).filter(
            models.Event.prediction == 0,
            models.Event.created_at >= day_start,
            models.Event.created_at < day_end
        ).count()
        trend.append({
            "date": day.strftime("%b %d"),
            "threats": threats,
            "normal": normal,
        })
    return trend


@router.get("/risk/users")
async def get_user_risk_scores(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    scores = db.query(models.RiskScore).order_by(
        desc(models.RiskScore.risk_score)
    ).limit(20).all()
    return [
        {
            "username": s.username,
            "riskScore": s.risk_score,
            "threatCount": s.threat_count,
            "lastSeen": s.last_seen.isoformat() if s.last_seen else datetime.utcnow().isoformat(),
        }
        for s in scores
    ]
