import os
import pickle
import logging
import numpy as np
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

MODEL_DIR = os.path.join(os.path.dirname(__file__), "models")
MODEL_PATH = os.path.join(MODEL_DIR, "xgboost_model.pkl")
VECTORIZER_PATH = os.path.join(MODEL_DIR, "tfidf_vectorizer.pkl")

_model = None
_vectorizer = None
_encoders = None
_model_loaded = False


def load_models():
    global _model, _vectorizer, _encoders, _model_loaded
    try:
        with open(MODEL_PATH, "rb") as f:
            _model = pickle.load(f)
        with open(VECTORIZER_PATH, "rb") as f:
            vec_data = pickle.load(f)
            _vectorizer = vec_data["vectorizer"]
            _encoders = vec_data["encoders"]
        _model_loaded = True
        logger.info("ML models loaded successfully")
    except Exception as e:
        logger.warning(f"Failed to load ML models: {e}. Using fallback scoring.")
        _model_loaded = False


def _safe_encode(encoder, value: str, default: int = 0) -> int:
    try:
        if hasattr(encoder, "classes_") and value not in encoder.classes_:
            return default
        return int(encoder.transform([value])[0])
    except Exception:
        return default


def predict_batch(events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Predict for a list of events in one vectorized pass — much faster than per-row."""
    if not events:
        return []

    if _model_loaded and _model and _vectorizer and _encoders:
        try:
            months, dates, levels, components, pids, templates, contents = [], [], [], [], [], [], []
            for e in events:
                months.append(_safe_encode(_encoders["month"], str(e.get("Month", "Jan"))))
                raw_date = str(e.get("Date", "1"))
                dates.append(int(raw_date) if raw_date.isdigit() else 1)
                levels.append(_safe_encode(_encoders["level"], str(e.get("Level", "INFO"))))
                components.append(_safe_encode(_encoders["component"], str(e.get("Component", "unknown"))))
                raw_pid = str(e.get("PID", "0"))
                pids.append(int(raw_pid) if raw_pid.isdigit() else 0)
                templates.append(_safe_encode(_encoders["event_template"], str(e.get("EventTemplate", "Uncategorized"))))
                contents.append(str(e.get("Content", "")))

            base_features = np.column_stack([months, dates, levels, components, pids, templates])
            content_vecs = _vectorizer.transform(contents).toarray()
            features = np.hstack([base_features, content_vecs])

            predictions = _model.predict(features).astype(int)
            probas = _model.predict_proba(features)

            results = []
            for i, e in enumerate(events):
                pred = int(predictions[i])
                conf = float(probas[i][pred])
                risk = _compute_risk_score(str(e.get("EventTemplate", "")), str(e.get("Content", "")), conf, pred)
                results.append({
                    "prediction": pred,
                    "confidence": round(conf, 4),
                    "risk_score": risk,
                    "is_malicious": pred == 1,
                })
            return results
        except Exception as ex:
            logger.warning(f"Batch ML prediction failed: {ex}. Falling back to rule-based.")

    return [_rule_based_scoring(str(e.get("EventTemplate", "")), str(e.get("Content", ""))) for e in events]


def predict(event: Dict[str, Any]) -> Dict[str, Any]:
    """Single-row prediction — wraps predict_batch for convenience."""
    results = predict_batch([event])
    return results[0] if results else _rule_based_scoring("", "")


def _rule_based_scoring(event_template: str, content: str) -> Dict[str, Any]:
    content_lower = content.lower()
    template_lower = event_template.lower()

    risk = 0
    if "privilege escalation" in template_lower: risk += 40
    if "command execution" in template_lower: risk += 30
    if "unauthorized access" in template_lower: risk += 35
    if "user added" in template_lower: risk += 20
    if "group membership" in template_lower: risk += 20
    if "powershell" in content_lower: risk += 25
    if "encoded" in content_lower or "base64" in content_lower: risk += 30
    if "failed" in content_lower or "denied" in content_lower: risk += 15
    if "sudo" in content_lower or "euid=0" in content_lower: risk += 20

    risk = min(risk, 100)
    is_malicious = risk >= 50
    confidence = min(0.5 + risk / 200, 0.95)
    return {
        "prediction": 1 if is_malicious else 0,
        "confidence": round(confidence, 4),
        "risk_score": risk,
        "is_malicious": is_malicious,
    }


def _compute_risk_score(event_template: str, content: str, confidence: float, prediction: int) -> int:
    base = int(confidence * 20) if prediction == 0 else int(confidence * 70) + 20
    tl = event_template.lower()
    cl = content.lower()
    if "privilege escalation" in tl: base += 20
    if "command execution" in tl: base += 15
    if "powershell" in cl: base += 10
    if "encoded" in cl or "base64" in cl: base += 15
    if "unauthorized" in tl: base += 15
    return min(base, 100)


def get_severity(risk_score: int) -> str:
    if risk_score >= 80: return "critical"
    if risk_score >= 60: return "high"
    if risk_score >= 40: return "medium"
    return "low"


load_models()
