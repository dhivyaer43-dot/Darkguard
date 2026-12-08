"""Hybrid detector: regex rules (mapped to the CCPA 13) + optional ML model."""
import os
import re
from rules import RULES
from ccpa import CCPA

MODEL_PATH = os.path.join(os.path.dirname(__file__), "ml", "models", "best_model.joblib")
ML_THRESHOLD = 0.85
_model = {"obj": None, "mtime": None}


def load_model():
    """Load the trained pipeline if present; reload automatically after retraining."""
    if not os.path.exists(MODEL_PATH):
        _model.update(obj=None, mtime=None)
        return None
    mtime = os.path.getmtime(MODEL_PATH)
    if _model["obj"] is None or _model["mtime"] != mtime:
        import joblib
        _model.update(obj=joblib.load(MODEL_PATH), mtime=mtime)
    return _model["obj"]


def _clean(t):
    return re.sub(r"\s+", " ", t or "").strip()


def detect(texts, use_ml=True):
    findings, seen = [], set()
    bundle = load_model() if use_ml else None
    for raw in texts:
        t = _clean(raw)
        if len(t) < 4 or len(t) > 400:
            continue
        hit = False
        for r in RULES:
            if r["pattern"].search(t):
                key = (r["ccpa_id"], t.lower())
                hit = True
                if key in seen:
                    continue
                seen.add(key)
                findings.append({"ccpa_id": r["ccpa_id"], "category": CCPA[r["ccpa_id"]],
                                 "label": r["label"], "severity": r["severity"],
                                 "text": t, "detected_by": "rule"})
        if bundle and not hit:
            p = float(bundle["pipeline"].predict_proba([t])[0][list(bundle["pipeline"].classes_).index(bundle["positive"])])
            if p >= ML_THRESHOLD and (0, t.lower()) not in seen:
                seen.add((0, t.lower()))
                findings.append({"ccpa_id": None, "category": "Unclassified (ML)",
                                 "label": f"ML flagged ({p:.0%})", "severity": 2,
                                 "text": t, "detected_by": "ml"})
    return findings


def trust_score(findings):
    """100 = clean. Each pattern loses 3 x severity per finding, capped at 20 points per pattern."""
    per = {}
    for f in findings:
        k = f.get("ccpa_id") or 0
        per[k] = per.get(k, 0) + 3 * int(f["severity"])
    return max(0, 100 - sum(min(v, 20) for v in per.values()))


def grade(score):
    return "Low risk" if score >= 80 else "Moderate risk" if score >= 50 else "High risk"
