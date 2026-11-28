from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "models" / "early_warning.joblib"


BAND_ORDER = ("low", "medium", "high")

# 兼容旧模型文件的默认值
DEFAULT_FEATURES = [
    "avg_score",
    "submission_rate",
    "log_total_clicks",
    "active_days",
    "log_quiz_clicks",
]
DEFAULT_THRESHOLD = 0.5
DEFAULT_MODEL_NAME = "logistic_regression"


@lru_cache(maxsize=1)
def load_artifact():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            "Model not found. Run: "
            "python scripts/train_early_warning.py"
        )

    return joblib.load(MODEL_PATH)


def build_feature_frame(
    avg_score,
    submission_rate,
    total_clicks,
    active_days,
    quiz_clicks,
):
    """Assemble the model input row from raw student indicators.

    Must stay in sync with add_derived_features() in
    scripts/train_early_warning.py.
    """
    total_clicks = max(0, total_clicks)
    active_days = max(0, active_days)
    quiz_clicks = max(0, quiz_clicks)

    return pd.DataFrame(
        [
            {
                "avg_score": avg_score,
                "submission_rate": submission_rate,
                "log_total_clicks": np.log1p(total_clicks),
                "active_days": active_days,
                "log_quiz_clicks": np.log1p(quiz_clicks),
                "quiz_share": quiz_clicks / (total_clicks + 1),
                "clicks_per_active_day": total_clicks / (active_days + 1),
                "score_x_submission": avg_score * submission_rate,
            }
        ]
    )


def escalate_band(band, minimum):
    if BAND_ORDER.index(minimum) > BAND_ORDER.index(band):
        return minimum
    return band

def assess_academic_risk(
    attendance_rate,
    avg_score,
    submission_rate,
    total_clicks,
    active_days,
    quiz_clicks,
):
    artifact = load_artifact()
    model = artifact["pipeline"]
    features = artifact.get("features", DEFAULT_FEATURES)
    threshold = float(artifact.get("threshold", DEFAULT_THRESHOLD))
    model_name = artifact.get("model_name", DEFAULT_MODEL_NAME)

    frame = build_feature_frame(
        avg_score=avg_score,
        submission_rate=submission_rate,
        total_clicks=total_clicks,
        active_days=active_days,
        quiz_clicks=quiz_clicks,
    )
    frame = frame.reindex(columns=features, fill_value=0)

    model_probability = float(model.predict_proba(frame)[0, 1])

    attendance_penalty = max(0.0, 75 - attendance_rate) / 100 * 0.15
    no_submission_boost = 0.10 if submission_rate == 0 else 0.0
    rule_adjustment = attendance_penalty + no_submission_boost

    risk_score = min(0.99, model_probability + rule_adjustment)

    if risk_score >= 0.7:
        risk_band = "high"
    elif risk_score >= threshold:
        risk_band = "medium"
    else:
        risk_band = "low"

    # Safety-net rules: critical indicators override a lenient model.
    safety_net = []
    if avg_score < 40:
        safety_net.append("average score below 40")
    if submission_rate == 0:
        safety_net.append("no assignments submitted")
    if attendance_rate < 50:
        safety_net.append("attendance below 50%")

    if safety_net:
        risk_band = escalate_band(risk_band, "medium")
        risk_score = max(risk_score, threshold)

        (
            "Daily engagement intensity (clicks per active day) is low."
            if total_clicks / (active_days + 1) < 15
            else "Daily engagement intensity is within the expected range."
        ),

    factors = [
        (
            "Early average score is below 50."
            if avg_score < 50
            else "Early average score is within an acceptable range."
        ),
        (
            "Assignment submission rate needs attention."
            if submission_rate < 0.7
            else "Assignment submission is relatively stable."
        ),
        (
            "Attendance rate is below 75%; a transparent rule-based adjustment has been applied."
            if attendance_rate < 75
            else "Attendance rate did not trigger an additional risk adjustment."
        ),
        (
            "The number of active days on the learning platform is low."
            if active_days < 12
            else "The number of active days on the learning platform is within the expected range."
        ),
    ]
    if safety_net:
        factors.append(
            "Safety-net rule triggered by: " + ", ".join(safety_net) + "."
        )

    if risk_band == "high":
        recommendation = (
            "It is recommended to arrange a mentor meeting within five working days "
            "and agree on a learning improvement plan with the student."
        )
    elif risk_band == "medium":
        recommendation = (
            "It is recommended to send a supportive reminder "
            "and review assignment submission and learning engagement next week."
        )
    else:
        recommendation = (
            "Continue routine observation; "
            "the current prototype does not indicate an urgent need for intervention."
        )

    return {
        "model_name": model_name,
        "threshold": threshold,
        "model_probability": model_probability,
        "attendance_penalty": attendance_penalty,
        "no_submission_boost": no_submission_boost,
        "rule_adjustment": rule_adjustment,
        "risk_score": risk_score,
        "risk_band": risk_band,
        "safety_net": bool(safety_net),
        "factors": factors,
        "recommendation": recommendation,
    }