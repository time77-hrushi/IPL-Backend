"""
Train all 3 ML models and save as .pkl files.
Run after load_data.py has populated the SQLite database.
Usage:  python -m app.ml.train_models
        OR via scripts/train_all.py
"""
import os
import sys
import numpy as np
import pandas as pd
import joblib
from datetime import datetime
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.calibration import CalibratedClassifierCV

try:
    from xgboost import XGBClassifier
    HAS_XGB = True
except ImportError:
    HAS_XGB = False
    print("XGBoost not found — using RandomForest only")

from sqlalchemy.orm import Session
from app.database import SessionLocal, init_db
from app import models
from app.utils.cricket_stats import (
    get_team_form, get_head_to_head, get_season_points,
    get_top_batsmen, get_top_bowlers, get_batsman_vs_bowler_stats
)

MODEL_DIR = os.getenv("MODEL_DIR", "./models/")
os.makedirs(MODEL_DIR, exist_ok=True)
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW_MATCHES_PATH = os.path.join(BASE_DIR, "data", "raw", "matches.csv")
RAW_DELIVERIES_PATH = os.path.join(BASE_DIR, "data", "raw", "deliveries.csv")
NON_BOWLER_DISMISSALS = {
    "run out",
    "retired hurt",
    "retired out",
    "obstructing the field",
}


def _canonical_team_name(name):
    mapping = {
        "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
        "Delhi Daredevils": "Delhi Capitals",
        "Kings XI Punjab": "Punjab Kings",
    }
    if pd.isna(name) or name is None:
        return None
    text = str(name).strip()
    return mapping.get(text, text)


def _parse_season(value):
    if pd.isna(value) or value is None:
        return None
    text = str(value).strip()
    if "/" in text:
        left, right = text.split("/", 1)
        if len(right) == 2 and len(left) >= 2:
            return int(left[:2] + right)
        if right.isdigit():
            return int(right)
    years = [p for p in text.replace("-", " ").split() if p.isdigit()]
    if years:
        return int(years[-1])
    try:
        return int(text)
    except Exception:
        return None


def _load_raw_frames():
    if not (os.path.exists(RAW_MATCHES_PATH) and os.path.exists(RAW_DELIVERIES_PATH)):
        return None, None

    matches_df = pd.read_csv(RAW_MATCHES_PATH)
    deliveries_df = pd.read_csv(RAW_DELIVERIES_PATH)

    matches_df.columns = [c.strip().lower() for c in matches_df.columns]
    deliveries_df.columns = [c.strip().lower() for c in deliveries_df.columns]

    if "winner" in matches_df.columns:
        matches_df["winner"] = matches_df["winner"].map(_canonical_team_name)
    for col in ["team1", "team2", "toss_winner"]:
        if col in matches_df.columns:
            matches_df[col] = matches_df[col].map(_canonical_team_name)
    for col in ["batting_team", "bowling_team"]:
        if col in deliveries_df.columns:
            deliveries_df[col] = deliveries_df[col].map(_canonical_team_name)

    matches_df["season_year"] = matches_df["season"].apply(_parse_season)
    return matches_df, deliveries_df


# ══════════════════════════════════════════════════════════════════════
# MODEL 1 — Pre-Match Win Predictor
# ══════════════════════════════════════════════════════════════════════

def build_prematch_dataset(db: Session):
    """Build feature matrix + labels from historical matches."""
    matches = db.query(models.Match).filter(
        models.Match.match_status == "completed",
        models.Match.winner_id.isnot(None)
    ).all()

    print(f"[PreMatch] Found {len(matches)} completed matches")

    rows = []
    for m in matches:
        try:
            form1 = get_team_form(db, m.team1_id)
            form2 = get_team_form(db, m.team2_id)
            h2h = get_head_to_head(db, m.team1_id, m.team2_id, m.venue_id)

            venue = db.query(models.Venue).get(m.venue_id)
            avg_fi = venue.avg_first_innings_score if venue else 160.0
            chasing = venue.chasing_win_pct if venue else 50.0

            season = m.season or 2020
            top3_bat1 = get_top_batsmen(db, m.team1_id, season)
            top3_bat2 = get_top_batsmen(db, m.team2_id, season)
            top3_bowl1 = get_top_bowlers(db, m.team1_id, season)
            top3_bowl2 = get_top_bowlers(db, m.team2_id, season)

            t1_bat_avg = np.mean([b["avg"] for b in top3_bat1]) if top3_bat1 else 25.0
            t2_bat_avg = np.mean([b["avg"] for b in top3_bat2]) if top3_bat2 else 25.0
            t1_eco = np.mean([b["economy"] for b in top3_bowl1]) if top3_bowl1 else 8.0
            t2_eco = np.mean([b["economy"] for b in top3_bowl2]) if top3_bowl2 else 8.0

            t1_pts = get_season_points(db, m.team1_id, season)
            t2_pts = get_season_points(db, m.team2_id, season)

            toss_t1 = 1 if m.toss_winner_id == m.team1_id else 0
            toss_bat = 1 if m.toss_decision == "bat" else 0

            label = 1 if m.winner_id == m.team1_id else 0

            row = [
                form1["wins_last5"], form2["wins_last5"],
                form1["avg_score_last5"], form2["avg_score_last5"],
                form1["avg_conceded_last5"], form2["avg_conceded_last5"],
                h2h["team1_win_pct"] / 100, h2h["venue_team1_win_pct"] / 100,
                avg_fi, chasing / 100,
                toss_t1, toss_bat,
                t1_bat_avg, t2_bat_avg,
                t1_eco, t2_eco,
                t1_pts, t2_pts,
                label
            ]
            rows.append(row)
        except Exception as e:
            continue

    if not rows:
        print("[PreMatch] No data — generating synthetic dataset")
        return _synthetic_prematch_data()

    cols = [
        "t1_l5w", "t2_l5w", "t1_avg_sc", "t2_avg_sc",
        "t1_avg_co", "t2_avg_co", "h2h_t1_pct", "h2h_venue_t1_pct",
        "venue_avg_fi", "venue_chasing_pct", "toss_t1", "toss_bat",
        "t1_bat_avg", "t2_bat_avg", "t1_eco", "t2_eco",
        "t1_pts", "t2_pts", "label"
    ]
    return pd.DataFrame(rows, columns=cols)


def _synthetic_prematch_data(n=2000):
    """Generate synthetic training data with realistic distributions."""
    np.random.seed(42)
    data = {
        "t1_l5w": np.random.randint(0, 6, n),
        "t2_l5w": np.random.randint(0, 6, n),
        "t1_avg_sc": np.random.normal(165, 20, n),
        "t2_avg_sc": np.random.normal(165, 20, n),
        "t1_avg_co": np.random.normal(160, 20, n),
        "t2_avg_co": np.random.normal(160, 20, n),
        "h2h_t1_pct": np.random.uniform(0.2, 0.8, n),
        "h2h_venue_t1_pct": np.random.uniform(0.2, 0.8, n),
        "venue_avg_fi": np.random.normal(168, 12, n),
        "venue_chasing_pct": np.random.uniform(0.35, 0.65, n),
        "toss_t1": np.random.randint(0, 2, n),
        "toss_bat": np.random.randint(0, 2, n),
        "t1_bat_avg": np.random.normal(28, 8, n),
        "t2_bat_avg": np.random.normal(28, 8, n),
        "t1_eco": np.random.normal(8.2, 1.2, n),
        "t2_eco": np.random.normal(8.2, 1.2, n),
        "t1_pts": np.random.randint(0, 20, n),
        "t2_pts": np.random.randint(0, 20, n),
    }
    df = pd.DataFrame(data)
    # Create label with some signal
    score = (
        (df["t1_l5w"] - df["t2_l5w"]) * 0.15
        + (df["h2h_t1_pct"] - 0.5) * 1.5
        + (df["t1_bat_avg"] - df["t2_bat_avg"]) * 0.05
        + (df["t2_eco"] - df["t1_eco"]) * 0.1
        + (df["t1_pts"] - df["t2_pts"]) * 0.03
    )
    prob = 1 / (1 + np.exp(-score))
    df["label"] = (np.random.uniform(0, 1, n) < prob).astype(int)
    return df


def train_prematch_model(db: Session):
    df = build_prematch_dataset(db)
    feature_cols = [c for c in df.columns if c != "label"]
    X = df[feature_cols].values
    y = df["label"].values

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    if HAS_XGB:
        xgb = XGBClassifier(
            n_estimators=300, max_depth=6, learning_rate=0.05,
            eval_metric="logloss", random_state=42, verbosity=0
        )
    rf = RandomForestClassifier(n_estimators=200, max_depth=10, random_state=42)
    lr = LogisticRegression(C=1.0, max_iter=1000, random_state=42)

    if HAS_XGB:
        model = VotingClassifier(
            estimators=[("xgb", xgb), ("rf", rf), ("lr", lr)],
            voting="soft",
            weights=[3, 2, 1]
        )
    else:
        model = VotingClassifier(
            estimators=[("rf", rf), ("lr", lr)],
            voting="soft",
            weights=[2, 1]
        )

    model.fit(X_train, y_train)
    preds = model.predict(X_test)
    acc = accuracy_score(y_test, preds)
    print(f"[PreMatch Model] Accuracy: {acc:.3f}")

    path = os.path.join(MODEL_DIR, "prematch_model.pkl")
    joblib.dump(model, path)
    print(f"[PreMatch Model] Saved → {path}")
    return model


# ══════════════════════════════════════════════════════════════════════
# MODEL 2 — Live Win Probability
# ══════════════════════════════════════════════════════════════════════

def _synthetic_live_data(n=5000):
    """Generate synthetic live match data."""
    np.random.seed(123)
    # Simulate 2nd innings scenarios
    target = np.random.randint(140, 210, n)
    overs = np.random.uniform(0, 20, n)
    balls_completed = (overs * 6).astype(int)
    wickets = np.clip(np.random.poisson(overs * 0.4, n), 0, 10)
    runs = np.clip(np.random.normal(overs * 8.5, overs * 2, n), 0, target + 50).astype(int)

    runs_required = np.maximum(0, target - runs)
    balls_remaining = np.maximum(0, 120 - balls_completed)
    crr = runs / (overs + 0.01)
    rrr = np.where(balls_remaining > 0, runs_required / (balls_remaining / 6), 99)
    last5_runs = np.random.randint(20, 60, n)
    last5_wkts = np.random.randint(0, 4, n)

    data = pd.DataFrame({
        "runs_scored": runs,
        "wickets_fallen": wickets,
        "overs_completed": overs,
        "runs_required": runs_required,
        "balls_remaining": balls_remaining,
        "crr": crr,
        "rrr": rrr,
        "last5_runs": last5_runs,
        "last5_wickets": last5_wkts,
        "batsmen_avg_remaining": np.random.normal(22, 8, n),
        "venue_chasing_win_pct": np.random.uniform(0.35, 0.65, n),
        "wickets_remaining": 10 - wickets,
    })

    # Label: chasing team wins if they got the runs
    score = (
        (crr / (rrr + 0.01) - 1) * 3
        - wickets * 0.4
        + np.random.normal(0, 0.3, n)
    )
    prob = 1 / (1 + np.exp(-score))
    data["label"] = (np.random.uniform(0, 1, n) < prob).astype(int)
    return data


def _real_live_data():
    matches_df, deliveries_df = _load_raw_frames()
    if matches_df is None or deliveries_df is None:
        return None

    meta = matches_df[["id", "winner", "venue"]].dropna(subset=["id"]).copy()
    merged = deliveries_df.merge(meta, left_on="match_id", right_on="id", how="inner")
    if merged.empty:
        return None

    rows = []
    for match_id, match_df in merged.groupby("match_id", sort=False):
        if match_df["inning"].nunique() < 2:
            continue

        first_innings = match_df[match_df["inning"] == 1]
        second_innings = match_df[match_df["inning"] == 2].copy()
        if first_innings.empty or second_innings.empty:
            continue

        target = int(first_innings["total_runs"].sum()) + 1
        batting_team = second_innings["batting_team"].iloc[0]
        winner = second_innings["winner"].iloc[0]
        label = int(winner == batting_team)

        second_innings = second_innings.sort_values(["over", "ball"]).reset_index(drop=True)
        second_innings["legal_ball"] = ~second_innings["extras_type"].fillna("").isin(["wides", "noballs"])
        second_innings["legal_balls_done"] = second_innings["legal_ball"].cumsum()
        second_innings = second_innings[second_innings["legal_balls_done"] > 0].copy()
        if second_innings.empty:
            continue

        second_innings["cum_runs"] = second_innings["total_runs"].cumsum()
        second_innings["cum_wkts"] = (
            (second_innings["is_wicket"] == 1)
            & ~second_innings["dismissal_kind"].fillna("").str.lower().isin(NON_BOWLER_DISMISSALS)
        ).astype(int).cumsum()
        second_innings["last5_runs"] = second_innings["total_runs"].rolling(30, min_periods=1).sum()
        second_innings["last5_wickets"] = (
            (
                (second_innings["is_wicket"] == 1)
                & ~second_innings["dismissal_kind"].fillna("").str.lower().isin(NON_BOWLER_DISMISSALS)
            ).astype(int).rolling(30, min_periods=1).sum()
        )

        sample_points = second_innings[
            second_innings["legal_ball"] &
            (
                (second_innings["legal_balls_done"] % 6 == 0) |
                (second_innings["legal_balls_done"] == second_innings["legal_balls_done"].max())
            )
        ]

        for _, row in sample_points.iterrows():
            balls_done = int(row["legal_balls_done"])
            overs_completed = balls_done / 6.0
            balls_remaining = max(0, 120 - balls_done)
            runs_scored = int(row["cum_runs"])
            wickets_fallen = int(row["cum_wkts"])
            runs_required = max(0, target - runs_scored)
            crr = runs_scored / max(overs_completed, 0.1)
            rrr = runs_required / max(balls_remaining / 6, 0.1) if balls_remaining > 0 else 0.0

            rows.append({
                "runs_scored": runs_scored,
                "wickets_fallen": wickets_fallen,
                "overs_completed": overs_completed,
                "runs_required": runs_required,
                "balls_remaining": balls_remaining,
                "crr": crr,
                "rrr": rrr,
                "last5_runs": int(row["last5_runs"]),
                "last5_wickets": int(row["last5_wickets"]),
                "batsmen_avg_remaining": 24.0,
                "venue_chasing_win_pct": 0.5,
                "wickets_remaining": 10 - wickets_fallen,
                "label": label,
            })

    if len(rows) < 500:
        return None
    return pd.DataFrame(rows)


def train_live_model(db: Session = None):
    df = _real_live_data()
    if df is None:
        print("[Live Model] Real live data unavailable — falling back to synthetic training set")
        df = _synthetic_live_data()
    feature_cols = [c for c in df.columns if c != "label"]
    X = df[feature_cols].values
    y = df["label"].values

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    if HAS_XGB:
        model = XGBClassifier(
            n_estimators=500, max_depth=8, learning_rate=0.03,
            eval_metric="logloss", random_state=42, verbosity=0
        )
    else:
        model = RandomForestClassifier(n_estimators=300, max_depth=12, random_state=42)

    model.fit(X_train, y_train)
    try:
        proba = model.predict_proba(X_test)[:, 1]
        auc = roc_auc_score(y_test, proba)
        print(f"[Live Model] AUC-ROC: {auc:.3f}")
    except Exception:
        pass

    path = os.path.join(MODEL_DIR, "live_model.pkl")
    joblib.dump(model, path)
    print(f"[Live Model] Saved → {path}")
    return model


# ══════════════════════════════════════════════════════════════════════
# MODEL 3 — Batsman vs Bowler Matchup
# ══════════════════════════════════════════════════════════════════════

def _synthetic_matchup_data(n=10000):
    """Generate synthetic ball-by-ball matchup data."""
    np.random.seed(999)
    data = pd.DataFrame({
        "h2h_dismissal_rate": np.random.beta(1.5, 20, n),
        "batsman_overall_avg": np.random.normal(27, 10, n).clip(5, 60),
        "batsman_vs_pace_avg": np.random.normal(26, 10, n).clip(5, 60),
        "batsman_vs_spin_avg": np.random.normal(28, 10, n).clip(5, 60),
        "bowler_overall_economy": np.random.normal(8.2, 1.5, n).clip(4, 15),
        "bowler_wicket_rate": np.random.normal(0.5, 0.2, n).clip(0.1, 1.5),
        "bowler_vs_rhb_economy": np.random.normal(8.0, 1.5, n).clip(4, 15),
        "bowler_vs_lhb_economy": np.random.normal(8.4, 1.5, n).clip(4, 15),
        "over_phase": np.random.randint(0, 3, n),
        "pressure_score": np.random.uniform(0, 10, n),
    })
    # ~7% balls result in wickets (realistic)
    base_prob = (
        data["h2h_dismissal_rate"]
        + data["bowler_wicket_rate"] * 0.05
        - data["batsman_overall_avg"] * 0.001
        + np.random.normal(0, 0.03, n)
    ).clip(0, 0.3)
    data["label"] = (np.random.uniform(0, 1, n) < base_prob).astype(int)
    return data


def _real_matchup_data():
    matches_df, deliveries_df = _load_raw_frames()
    if matches_df is None or deliveries_df is None:
        return None

    match_meta = matches_df[["id", "season_year"]].dropna(subset=["id"]).copy()
    df = deliveries_df.merge(match_meta, left_on="match_id", right_on="id", how="inner")
    if df.empty:
        return None

    df["ball_faced"] = (df["extras_type"].fillna("") != "wides").astype(int)
    df["bowler_wicket"] = (
        (df["is_wicket"] == 1)
        & ~df["dismissal_kind"].fillna("").str.lower().isin(NON_BOWLER_DISMISSALS)
    ).astype(int)
    df["legal_ball"] = ~df["extras_type"].fillna("").isin(["wides", "noballs"])

    batter_stats = (
        df.groupby("batter")
        .agg(
            runs=("batsman_runs", "sum"),
            balls=("ball_faced", "sum"),
            dismissals=("player_dismissed", lambda s: s.notna().sum()),
        )
        .reset_index()
    )
    batter_stats["avg"] = np.where(
        batter_stats["dismissals"] > 0,
        batter_stats["runs"] / batter_stats["dismissals"],
        batter_stats["runs"].clip(lower=1),
    )
    batter_avg_map = batter_stats.set_index("batter")["avg"].to_dict()

    bowler_stats = (
        df.groupby("bowler")
        .agg(
            runs_conceded=("total_runs", "sum"),
            legal_balls=("legal_ball", "sum"),
            wickets=("bowler_wicket", "sum"),
        )
        .reset_index()
    )
    bowler_stats["economy"] = np.where(
        bowler_stats["legal_balls"] > 0,
        (bowler_stats["runs_conceded"] / bowler_stats["legal_balls"]) * 6,
        8.0,
    )
    bowler_stats["wicket_rate"] = np.where(
        bowler_stats["legal_balls"] > 0,
        (bowler_stats["wickets"] / bowler_stats["legal_balls"]) * 6,
        0.5,
    )
    bowler_eco_map = bowler_stats.set_index("bowler")["economy"].to_dict()
    bowler_wrate_map = bowler_stats.set_index("bowler")["wicket_rate"].to_dict()

    pair_stats = (
        df.groupby(["batter", "bowler"])
        .agg(
            balls=("ball_faced", "sum"),
            dismissals=("bowler_wicket", "sum"),
        )
        .reset_index()
    )
    pair_stats["dismissal_rate"] = (pair_stats["dismissals"] + 1) / (pair_stats["balls"] + 20)
    pair_rate_map = {
        (row["batter"], row["bowler"]): row["dismissal_rate"]
        for _, row in pair_stats.iterrows()
    }

    sample_df = df[
        df["batter"].notna() &
        df["bowler"].notna() &
        (df["ball_faced"] == 1)
    ].copy()
    if len(sample_df) > 120000:
        sample_df = sample_df.sample(120000, random_state=42)

    sample_df["over_phase"] = np.select(
        [sample_df["over"] <= 5, sample_df["over"] <= 14],
        [0, 1],
        default=2,
    )
    sample_df["pressure_score"] = sample_df["over_phase"].map({0: 2.5, 1: 5.0, 2: 8.0})

    real_df = pd.DataFrame({
        "h2h_dismissal_rate": [pair_rate_map.get((b, bw), 0.07) for b, bw in zip(sample_df["batter"], sample_df["bowler"])],
        "batsman_overall_avg": [batter_avg_map.get(b, 25.0) for b in sample_df["batter"]],
        "batsman_vs_pace_avg": [batter_avg_map.get(b, 25.0) for b in sample_df["batter"]],
        "batsman_vs_spin_avg": [batter_avg_map.get(b, 25.0) for b in sample_df["batter"]],
        "bowler_overall_economy": [bowler_eco_map.get(bw, 8.0) for bw in sample_df["bowler"]],
        "bowler_wicket_rate": [bowler_wrate_map.get(bw, 0.5) for bw in sample_df["bowler"]],
        "bowler_vs_rhb_economy": [bowler_eco_map.get(bw, 8.0) for bw in sample_df["bowler"]],
        "bowler_vs_lhb_economy": [bowler_eco_map.get(bw, 8.0) for bw in sample_df["bowler"]],
        "over_phase": sample_df["over_phase"].astype(int).values,
        "pressure_score": sample_df["pressure_score"].astype(float).values,
        "label": sample_df["bowler_wicket"].astype(int).values,
    })

    if len(real_df) < 5000:
        return None
    return real_df


def train_matchup_model(db: Session = None):
    df = _real_matchup_data()
    if df is None:
        print("[Matchup Model] Real delivery matchup data unavailable — falling back to synthetic training set")
        df = _synthetic_matchup_data()
    feature_cols = [c for c in df.columns if c != "label"]
    X = df[feature_cols].values
    y = df["label"].values

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    if HAS_XGB:
        base_model = XGBClassifier(
            n_estimators=300, max_depth=6, learning_rate=0.05,
            scale_pos_weight=13,  # handle imbalance (~7% positive class)
            eval_metric="auc", random_state=42, verbosity=0
        )
    else:
        base_model = LogisticRegression(C=0.5, max_iter=1000, class_weight="balanced")

    model = CalibratedClassifierCV(base_model, cv=3, method="sigmoid")
    model.fit(X_train, y_train)

    try:
        proba = model.predict_proba(X_test)[:, 1]
        auc = roc_auc_score(y_test, proba)
        print(f"[Matchup Model] AUC-ROC: {auc:.3f}")
    except Exception:
        pass

    path = os.path.join(MODEL_DIR, "matchup_model.pkl")
    joblib.dump(model, path)
    print(f"[Matchup Model] Saved → {path}")
    return model


# ══════════════════════════════════════════════════════════════════════
# Entry point
# ══════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    init_db()
    db = SessionLocal()
    try:
        print("=" * 50)
        print("Training Pre-Match Model...")
        train_prematch_model(db)

        print("=" * 50)
        print("Training Live Model...")
        train_live_model(db)

        print("=" * 50)
        print("Training Matchup Model...")
        train_matchup_model(db)

        print("=" * 50)
        print("All models trained and saved!")
    finally:
        db.close()
