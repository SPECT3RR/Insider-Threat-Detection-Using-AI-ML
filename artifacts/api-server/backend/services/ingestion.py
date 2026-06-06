import json
import logging
import uuid
from datetime import datetime
from typing import Any, Dict, Iterable, List

from sqlalchemy.orm import Session

import models
from ml.predictor import get_severity, predict_batch
from services.normalizer import generate_alert_description, normalize_csv_row

logger = logging.getLogger(__name__)


def _json_text(value: Any, limit: int = 4000) -> str:
    try:
        return json.dumps(value, default=str, ensure_ascii=True)[:limit]
    except Exception:
        return json.dumps({"value": str(value)}, ensure_ascii=True)[:limit]


def ingest_raw_events(
    db: Session,
    raw_events: Iterable[Dict[str, Any]],
    source: str,
    max_rows: int = 5000,
) -> Dict[str, Any]:
    """Normalize, score, and persist one batch of raw host or uploaded events."""
    raw_rows = list(raw_events)[:max_rows]
    normalized_rows: List[Dict[str, Any]] = []
    valid_raw: List[Dict[str, Any]] = []

    for raw in raw_rows:
        try:
            normalized = normalize_csv_row(raw)
            if normalized is not None:
                normalized_rows.append(normalized)
                valid_raw.append(raw)
        except Exception as exc:
            logger.debug("Skipping unprocessable event: %s", exc)

    if not normalized_rows:
        return {
            "eventsProcessed": 0,
            "threatsDetected": 0,
            "alertsGenerated": 0,
            "batchId": None,
        }

    ml_results = predict_batch(normalized_rows)
    batch_id = f"{source[:40]}-{uuid.uuid4().hex[:12]}"
    now = datetime.utcnow()

    event_mappings = []
    for normalized, raw, result in zip(normalized_rows, valid_raw, ml_results):
        event_mappings.append(
            {
                "month": normalized.get("Month"),
                "date": normalized.get("Date"),
                "time": normalized.get("Time"),
                "level": normalized.get("Level"),
                "component": normalized.get("Component"),
                "pid": normalized.get("PID"),
                "content": normalized.get("Content", "")[:4000],
                "event_id": normalized.get("EventId"),
                "event_template": normalized.get("EventTemplate"),
                "prediction": result["prediction"],
                "confidence": result["confidence"],
                "risk_score": result["risk_score"],
                "username_hash": normalized.get("Username"),
                "raw_event": _json_text(raw),
                "upload_id": batch_id,
                "created_at": now,
            }
        )

    try:
        db.bulk_insert_mappings(models.Event, event_mappings)
        db.flush()

        inserted_events = (
            db.query(models.Event)
            .filter(models.Event.upload_id == batch_id)
            .order_by(models.Event.id)
            .all()
        )

        alert_mappings = []
        risk_updates: Dict[str, Dict[str, int]] = {}

        for event, normalized, raw, result in zip(
            inserted_events, normalized_rows, valid_raw, ml_results
        ):
            if not (result["is_malicious"] or event.risk_score >= 40):
                continue

            template = normalized.get("EventTemplate", "Uncategorized")
            raw_username = normalized.get("RawUsername", "")
            alert_mappings.append(
                {
                    "event_id": event.id,
                    "title": (
                        f"{template} Detected"
                        if template != "Uncategorized"
                        else f"Suspicious Activity (Risk: {event.risk_score})"
                    ),
                    "description": generate_alert_description(
                        template, normalized.get("Content", ""), event.risk_score
                    ),
                    "severity": get_severity(event.risk_score),
                    "status": "open",
                    "risk_score": event.risk_score,
                    "confidence": result["confidence"],
                    "username": raw_username,
                    "event_template": template,
                    "raw_event": _json_text(raw),
                    "normalized_event": _json_text(normalized),
                    "created_at": now,
                }
            )

            if raw_username:
                update = risk_updates.setdefault(
                    raw_username, {"max_risk": 0, "threat_count": 0}
                )
                update["max_risk"] = max(update["max_risk"], event.risk_score)
                update["threat_count"] += 1

        if alert_mappings:
            db.bulk_insert_mappings(models.Alert, alert_mappings)

        for username, update in risk_updates.items():
            score = (
                db.query(models.RiskScore)
                .filter(models.RiskScore.username == username)
                .first()
            )
            if score:
                score.risk_score = max(score.risk_score, update["max_risk"])
                score.threat_count += update["threat_count"]
                score.last_seen = now
            else:
                db.add(
                    models.RiskScore(
                        username=username,
                        risk_score=update["max_risk"],
                        threat_count=update["threat_count"],
                        last_seen=now,
                    )
                )

        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "eventsProcessed": len(normalized_rows),
        "threatsDetected": sum(1 for result in ml_results if result["is_malicious"]),
        "alertsGenerated": len(alert_mappings),
        "batchId": batch_id,
    }
