from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from database import get_db
import models
from auth import get_current_user
from services.time_utils import utc_isoformat

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("")
async def list_audit_logs(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    total = db.query(models.AuditLog).count()
    logs = db.query(models.AuditLog).order_by(desc(models.AuditLog.created_at)).offset(offset).limit(limit).all()
    return {
        "logs": [
            {
                "id": log.id,
                "action": log.action,
                "userId": log.user_id,
                "username": log.user.username if log.user else None,
                "details": log.details,
                "ipAddress": log.ip_address,
                "createdAt": utc_isoformat(log.created_at) if log.created_at else None,
            }
            for log in logs
        ],
        "total": total,
    }
