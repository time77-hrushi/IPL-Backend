"""
Load and serve all 3 trained ML models
"""
import os
import numpy as np
import joblib
from typing import Tuple, Optional
from dotenv import load_dotenv

load_dotenv()

MODEL_DIR = os.getenv("MODEL_DIR", "./models/")

_prematch_model = None
_live_model = None
_matchup_model = None


def _load_model(name: str):
    path = os.path.join(MODEL_DIR, name)
    if os.path.exists(path):
        return joblib.load(path)
    return None


def get_prematch_model():
    global _prematch_model
    if _prematch_model is None:
        _prematch_model = _load_model("prematch_model.pkl")
    return _prematch_model


def get_live_model():
    global _live_model
    if _live_model is None:
        _live_model = _load_model("live_model.pkl")
    return _live_model


def get_matchup_model():
    global _matchup_model
    if _matchup_model is None:
        _matchup_model = _load_model("matchup_model.pkl")
    return _matchup_model


def predict_prematch(features: np.ndarray) -> Tuple[float, float]:
    """Return (team1_win_prob, team2_win_prob) as percentages."""
    model = get_prematch_model()
    if model is None:
        # Fallback: use simple heuristic from features
        return _heuristic_prematch(features)
    proba = model.predict_proba(features)[0]
    # Ensure output is [prob_class0, prob_class1] → team2_win, team1_win
    if len(proba) == 2:
        return round(proba[1] * 100, 1), round(proba[0] * 100, 1)
    return 50.0, 50.0


def predict_live(features: np.ndarray) -> Tuple[float, float]:
    """Return (batting_team_win_prob, fielding_team_win_prob) as percentages."""
    model = get_live_model()
    if model is None:
        return _heuristic_live(features)
    proba = model.predict_proba(features)[0]
    if len(proba) == 2:
        return round(proba[1] * 100, 1), round(proba[0] * 100, 1)
    return 50.0, 50.0


def predict_matchup(features: np.ndarray) -> Tuple[float, float]:
    """Return (dismissal_prob, expected_runs_per_ball)."""
    model = get_matchup_model()
    if model is None:
        return _heuristic_matchup(features)
    proba = model.predict_proba(features)[0]
    dismissal_prob = proba[1] * 100 if len(proba) == 2 else 7.0
    # Estimate expected runs per ball from features
    expected_rpb = max(0.5, 1.3 - (features[0][0] * 2))
    return round(dismissal_prob, 1), round(expected_rpb, 2)


# ── Heuristic fallbacks when model files don't exist ──────────────────

def _heuristic_prematch(features: np.ndarray) -> Tuple[float, float]:
    """Simple heuristic based on form and H2H."""
    f = features[0]
    score = 50.0
    score += (f[0] - f[1]) * 3       # wins_last5 delta
    score += (f[6] - 0.5) * 20       # h2h advantage
    score += (f[12] - f[13]) * 0.3   # batting avg delta
    score -= (f[14] - f[15]) * 2     # economy delta (lower is better)
    score = max(20.0, min(80.0, score))
    return round(score, 1), round(100 - score, 1)


def _heuristic_live(features: np.ndarray) -> Tuple[float, float]:
    """Heuristic for live probability based on RRR vs CRR."""
    f = features[0]
    rrr = f[6]
    crr = f[5]
    wickets = f[1]
    balls_remaining = f[4]

    if rrr == 0:
        # First innings — estimate based on score vs expected
        prob = 50 + (f[0] - 80) * 0.2
    else:
        ratio = crr / rrr if rrr > 0 else 1.0
        prob = min(85, max(15, 50 + (ratio - 1) * 40 - wickets * 3))

    return round(prob, 1), round(100 - prob, 1)


def _heuristic_matchup(features: np.ndarray) -> Tuple[float, float]:
    """Heuristic for matchup dismissal probability."""
    f = features[0]
    base = f[0] * 100  # h2h dismissal rate
    if base == 0:
        base = 7.0
    return round(min(25, max(3, base)), 1), 1.3
