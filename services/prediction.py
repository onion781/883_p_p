from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "models" / "early_warning.joblib"


@lru_cache(maxsize=1)
def load_model():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            "Model not found. Run: "
            "python scripts/train_early_warning.py"
        )

    artifact = joblib.load(MODEL_PATH)
    return artifact["pipeline"]


def assess_academic_risk(
    attendance_rate,
    avg_score,
    submission_rate,
    total_clicks,
    active_days,
    quiz_clicks,
):
    features = pd.DataFrame(
        [
            {
                "avg_score": avg_score,
                "submission_rate": submission_rate,
                "log_total_clicks": np.log1p(total_clicks),
                "active_days": active_days,
                "log_quiz_clicks": np.log1p(quiz_clicks),
            }
        ]
    )

    model = load_model()
    model_probability = float(
        model.predict_proba(features)[0, 1]
    )

    attendance_penalty = (
        max(0, 75 - attendance_rate) / 100 * 0.15
    )

    risk_score = min(
        0.99,
        model_probability + attendance_penalty,
    )

    if risk_score >= 0.7:
        risk_band = "high"
    elif risk_score >= 0.4:
        risk_band = "medium"
    else:
        risk_band = "low"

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
        "model_probability": model_probability,
        "attendance_penalty": attendance_penalty,
        "risk_score": risk_score,
        "risk_band": risk_band,
        "factors": factors,
        "recommendation": recommendation,
    }