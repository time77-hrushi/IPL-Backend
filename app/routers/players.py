"""
Player and matchup endpoints
"""
import asyncio
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app import models, schemas
from app.ml.features import build_matchup_features
from app.ml.predict import predict_matchup
from app.ai.claude_client import get_matchup_analysis
from app.utils.cricket_stats import (
    get_player_stats, get_batsman_vs_bowler_stats
)

router = APIRouter(prefix="/api/players", tags=["players"])
matchup_router = APIRouter(prefix="/api", tags=["matchup"])


@router.get("")
def search_players(
    name: str = Query(""),
    db: Session = Depends(get_db),
    limit: int = Query(20, le=50),
):
    """Search players by name."""
    query = db.query(models.Player)
    if name:
        query = query.filter(models.Player.name.ilike(f"%{name}%"))
    return query.limit(limit).all()


@router.get("/{player_id}")
def get_player(player_id: int, db: Session = Depends(get_db)):
    """Get player profile with career stats."""
    player = db.query(models.Player).get(player_id)
    if not player:
        raise HTTPException(404, "Player not found")
    stats = get_player_stats(db, player_id)
    return {
        "player": player,
        "latest_season_stats": stats,
    }


@matchup_router.get("/matchup")
async def player_matchup(
    batsman_id: Optional[int] = Query(None),
    bowler_id: Optional[int] = Query(None),
    batsman: Optional[str] = Query(None),
    bowler: Optional[str] = Query(None),
    over: int = Query(10),
    current_score: str = Query("80/2"),
    db: Session = Depends(get_db),
):
    """Batsman vs Bowler matchup prediction."""
    batsman_player = None
    bowler_player = None

    if batsman_id is not None:
        batsman_player = db.query(models.Player).get(batsman_id)
    elif batsman:
        batsman_player = db.query(models.Player).filter(
            models.Player.name.ilike(batsman)
        ).first()

    if bowler_id is not None:
        bowler_player = db.query(models.Player).get(bowler_id)
    elif bowler:
        bowler_player = db.query(models.Player).filter(
            models.Player.name.ilike(bowler)
        ).first()

    if not batsman_player:
        raise HTTPException(404, f"Batsman '{batsman or batsman_id}' not found")
    if not bowler_player:
        raise HTTPException(404, f"Bowler '{bowler or bowler_id}' not found")

    # Get H2H stats
    h2h = get_batsman_vs_bowler_stats(db, batsman_player.id, bowler_player.id)

    # Get individual stats
    bat_stats = get_player_stats(db, batsman_player.id)
    bowl_stats = get_player_stats(db, bowler_player.id)

    bat_avg = bat_stats.avg if bat_stats else 28.0
    bat_sr = bat_stats.strike_rate if bat_stats else 130.0
    bowl_eco = bowl_stats.economy if bowl_stats else 8.2
    bowl_wkts = bowl_stats.wickets if bowl_stats else 15

    # Over phase
    if over <= 6:
        phase = "powerplay"
        phase_code = 0
    elif over <= 14:
        phase = "middle"
        phase_code = 1
    else:
        phase = "death"
        phase_code = 2

    # Build features
    features = build_matchup_features(
        h2h_dismissal_rate=h2h["h2h_dismissal_rate"],
        batsman_overall_avg=bat_avg,
        batsman_vs_pace_avg=bat_avg * 0.95 if bowler_player.bowling_style == "pace" else bat_avg * 1.05,
        batsman_vs_spin_avg=bat_avg * 1.05 if bowler_player.bowling_style != "pace" else bat_avg * 0.95,
        bowler_overall_economy=bowl_eco,
        bowler_wicket_rate=bowl_wkts / max(bowl_stats.matches_bowled if bowl_stats else 1, 1) * 10,
        bowler_vs_rhb_economy=bowl_eco * 0.97 if batsman_player.batting_style == "right" else bowl_eco * 1.05,
        bowler_vs_lhb_economy=bowl_eco * 1.05 if batsman_player.batting_style == "right" else bowl_eco * 0.97,
        over_phase=phase_code,
        pressure_score=min(10, (phase_code * 3 + 2)),
    )

    dismissal_prob, exp_rpb = predict_matchup(features)

    # Claude analysis
    wickets_str = current_score.split("/")[1] if "/" in current_score else "2"
    claude_result = await asyncio.to_thread(
        get_matchup_analysis,
        batsman_player.name, batsman_player.team.name if batsman_player.team else "Unknown",
        batsman_player.batting_style or "right",
        bat_avg, bat_sr,
        bat_avg * 0.95, bat_avg * 1.05,
        "45, 12, 67, 23, 38",
        bowler_player.name, bowler_player.team.name if bowler_player.team else "Unknown",
        bowler_player.bowling_style or "pace",
        bowl_eco, 22.0, bowl_wkts,
        bowl_eco * 0.97, bowl_eco * 1.05,
        "2/34, 1/28, 3/22",
        h2h["h2h_balls"], h2h["h2h_runs"], h2h["h2h_dismissals"],
        over, phase,
        current_score.split("/")[0] if "/" in current_score else "80",
        int(wickets_str)
    )

    if claude_result is None:
        adv = "batsman" if exp_rpb > 1.3 else "bowler"
        claude_result = {
            "dismissal_probability": dismissal_prob,
            "expected_runs_per_ball": exp_rpb,
            "advantage": adv,
            "advantage_score": 3 if adv == "batsman" else -3,
            "bowler_likely_plan": f"Short balls + yorker combination in {phase}",
            "batsman_likely_response": "Wait for loose balls, attack width outside off",
            "key_delivery_to_watch": "Full yorker at boot-polish line",
            "historical_pattern": f"{h2h['h2h_balls']} balls faced with {h2h['h2h_dismissals']} dismissals between them",
            "verdict": f"{batsman_player.name} holds slight edge in current form",
            "confidence": "medium",
            "confidence_reason": f"Based on {h2h['h2h_balls']} balls of H2H data",
        }

    return {
        "batsman": {
            "id": batsman_player.id, "name": batsman_player.name,
            "team_id": batsman_player.team_id,
            "role": batsman_player.role,
            "batting_style": batsman_player.batting_style,
            "bowling_style": batsman_player.bowling_style,
        },
        "bowler": {
            "id": bowler_player.id, "name": bowler_player.name,
            "team_id": bowler_player.team_id,
            "role": bowler_player.role,
            "batting_style": bowler_player.batting_style,
            "bowling_style": bowler_player.bowling_style,
        },
        "dismissal_probability": claude_result.get("dismissal_probability", dismissal_prob),
        "expected_runs_per_ball": claude_result.get("expected_runs_per_ball", exp_rpb),
        "advantage": claude_result.get("advantage", "neutral"),
        "advantage_score": claude_result.get("advantage_score", 0),
        "bowler_likely_plan": claude_result.get("bowler_likely_plan", ""),
        "batsman_likely_response": claude_result.get("batsman_likely_response", ""),
        "key_delivery_to_watch": claude_result.get("key_delivery_to_watch", ""),
        "historical_pattern": claude_result.get("historical_pattern", ""),
        "verdict": claude_result.get("verdict", ""),
        "confidence": claude_result.get("confidence", "medium"),
        "confidence_reason": claude_result.get("confidence_reason", ""),
        "h2h_balls": h2h["h2h_balls"],
        "h2h_runs": h2h["h2h_runs"],
        "h2h_dismissals": h2h["h2h_dismissals"],
    }
