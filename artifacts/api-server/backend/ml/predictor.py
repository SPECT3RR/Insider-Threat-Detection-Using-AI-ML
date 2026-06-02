import os
import pickle
import logging
import numpy as np
from typing import Dict, Any, Optional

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
        if hasattr(encoder, 'classes_') and value not in encoder.classes_:
            return default
        return int(encoder.transform([value])[0])
    except Exception:
        return default


def predict(event: Dict[str, Any]) -> Dict[str, Any]:
    month = str(event.get("Month", "Jan"))
    date_val = int(event.get("Date", 1)) if str(event.get("Date", "1")).isdigit() else 1
    level = str(event.get("Level", "INFO"))
    component = str(event.get("Component", "unknown"))
    pid = int(event.get("PID", 0)) if str(event.get("PID", "0")).isdigit() else 0
    content = str(event.get("Content", ""))
    event_template = str(event.get("EventTemplate", "Uncategorized"))

    if _model_loaded and _model and _vectorizer and _encoders:
        try:
            month_enc = _safe_encode(_encoders["month"], month)
            level_enc = _safe_encode(_encoders["level"], level)
            component_enc = _safe_encode(_encoders["component"], component)
            template_enc = _safe_encode(_encoders["event_template"], event_template)

            content_vec = _vectorizer.transform([content]).toarray()
            base_features = np.array([[month_enc, date_val, level_enc, component_enc, pid, template_enc]])
            features = np.hstack((base_features, content_vec))

            prediction = int(_model.predict(features)[0])
            proba = _model.predict_proba(features)[0]
            confidence = float(proba[prediction])

            risk_score = _compute_risk_score(event_template, content, confidence, prediction)
            return {
                "prediction": prediction,
                "confidence": round(confidence, 4),
                "risk_score": risk_score,
                "is_malicious": prediction == 1,
            }
        except Exception as e:
            logger.warning(f"ML prediction failed: {e}. Falling back to rule-based scoring.")

    return _rule_based_scoring(event_template, content)


def _rule_based_scoring(event_template: str, content: str) -> Dict[str, Any]:
    content_lower = content.lower()
    template_lower = event_template.lower()

    risk = 0
    if "privilege escalation" in template_lower:
        risk += 40
    if "command execution" in template_lower:
        risk += 30
    if "unauthorized access" in template_lower:
        risk += 35
    if "user added" in template_lower:
        risk += 20
    if "group membership" in template_lower:
        risk += 20
    if "powershell" in content_lower:
        risk += 25
    if "encoded" in content_lower or "base64" in content_lower:
        risk += 30
    if "failed" in content_lower or "denied" in content_lower:
        risk += 15
    if "sudo" in content_lower or "root" in content_lower:
        risk += 20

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
    if prediction == 0:
        base = int(confidence * 20)
    else:
        base = int(confidence * 70) + 20

    template_lower = event_template.lower()
    content_lower = content.lower()

    if "privilege escalation" in template_lower:
        base += 20
    if "command execution" in template_lower:
        base += 15
    if "powershell" in content_lower:
        base += 10
    if "encoded" in content_lower or "base64" in content_lower:
        base += 15
    if "unauthorized" in template_lower:
        base += 15

    return min(base, 100)


def get_severity(risk_score: int) -> str:
    if risk_score >= 80:
        return "critical"
    elif risk_score >= 60:
        return "high"
    elif risk_score >= 40:
        return "medium"
    return "low"


load_models()
