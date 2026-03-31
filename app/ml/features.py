"""
Feature engineering for all 3 ML models
"""
import numpy as np
from datetime import datetime
from typing import Dict, List, Optional
from sqlalchemy.orm import Session
from app.utils.cricket_stats import (
    get_team_form, get_head_to_head, get_top_batsmen,
    get_top_bowlers, get_season_points
)
from app import models


def build_prematch_features(
    db: Session,
    team1_id: int,
    team2_id: int,
    venue_id: int,
    toss_winner_id: Optional[int] = None,
    toss_decision: Optional[str] = None,
    season: Optional[int] = None,
) -> np.ndarray:
    """Build 18-feature vector for pre-match win predictor."""

    if season is None:
        latest = db.query(models.PlayerSeasonStats.season).order_by(
            models.PlayerSeasonStats.season.desc()
        ).first()
        season = latest[0] if latest and latest[0] else datetime.now().year - 1

    form1 = get_team_form(db, team1_id)
    form2 = get_team_form(db, team2_id)
    h2h = get_head_to_head(db, team1_id, team2_id, venue_id)

    venue = db.query(models.Venue).filter(models.Venue.id == venue_id).first()
    avg_first_innings = venue.avg_first_innings_score if venue else 160.0
    chasing_win_pct = venue.chasing_win_pct if venue else 50.0

    top3_bat1 = get_top_batsmen(db, team1_id, season)
    top3_bat2 = get_top_batsmen(db, team2_id, season)
    top3_bowl1 = get_top_bowlers(db, team1_id, season)
    top3_bowl2 = get_top_bowlers(db, team2_id, season)

    t1_bat_avg = np.mean([b["avg"] for b in top3_bat1]) if top3_bat1 else 25.0
    t2_bat_avg = np.mean([b["avg"] for b in top3_bat2]) if top3_bat2 else 25.0
    t1_bowl_eco = np.mean([b["economy"] for b in top3_bowl1]) if top3_bowl1 else 8.0
    t2_bowl_eco = np.mean([b["economy"] for b in top3_bowl2]) if top3_bowl2 else 8.0

    t1_points = get_season_points(db, team1_id, season)
    t2_points = get_season_points(db, team2_id, season)

    toss_is_team1 = 1 if toss_winner_id == team1_id else 0
    toss_bat = 1 if toss_decision == "bat" else 0

    features = np.array([
        form1["wins_last5"],              # 0
        form2["wins_last5"],              # 1
        form1["avg_score_last5"],         # 2
        form2["avg_score_last5"],         # 3
        form1["avg_conceded_last5"],      # 4
        form2["avg_conceded_last5"],      # 5
        h2h["team1_win_pct"] / 100,      # 6
        h2h["venue_team1_win_pct"] / 100, # 7
        avg_first_innings,                # 8
        chasing_win_pct / 100,           # 9
        toss_is_team1,                   # 10
        toss_bat,                        # 11
        t1_bat_avg,                      # 12
        t2_bat_avg,                      # 13
        t1_bowl_eco,                     # 14
        t2_bowl_eco,                     # 15
        t1_points,                       # 16
        t2_points,                       # 17
    ]).reshape(1, -1)

    return features


def build_live_features(
    runs_scored: int,
    wickets_fallen: int,
    overs_completed: float,
    runs_required: int,
    balls_remaining: int,
    crr: float,
    rrr: float,
    last5_runs: int,
    last5_wickets: int,
    batsmen_avg_remaining: float,
    venue_chasing_win_pct: float,
    is_second_innings: bool = True,
) -> np.ndarray:
    """Build 12-feature vector for live win probability model."""

    wickets_remaining = 10 - wickets_fallen

    features = np.array([
        runs_scored,                # 0
        wickets_fallen,             # 1
        overs_completed,            # 2
        runs_required if is_second_innings else 0,    # 3
        balls_remaining,            # 4
        crr,                        # 5
        rrr if is_second_innings else 0.0,            # 6
        last5_runs,                 # 7
        last5_wickets,              # 8
        batsmen_avg_remaining,      # 9
        venue_chasing_win_pct / 100, # 10
        wickets_remaining,          # 11
    ]).reshape(1, -1)

    return features


def build_matchup_features(
    h2h_dismissal_rate: float,
    batsman_overall_avg: float,
    batsman_vs_pace_avg: float,
    batsman_vs_spin_avg: float,
    bowler_overall_economy: float,
    bowler_wicket_rate: float,
    bowler_vs_rhb_economy: float,
    bowler_vs_lhb_economy: float,
    over_phase: int,               # 0=powerplay, 1=middle, 2=death
    pressure_score: float,
) -> np.ndarray:
    """Build 10-feature vector for batsman vs bowler matchup model."""

    features = np.array([
        h2h_dismissal_rate,
        batsman_overall_avg,
        batsman_vs_pace_avg,
        batsman_vs_spin_avg,
        bowler_overall_economy,
        bowler_wicket_rate,
        bowler_vs_rhb_economy,
        bowler_vs_lhb_economy,
        over_phase,
        pressure_score,
    ]).reshape(1, -1)

    return features
