"""
Prediction endpoints
"""
import asyncio
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app import models, schemas
from app.ml.features import build_prematch_features, build_live_features
from app.ml.predict import predict_prematch, predict_live
from app.ai.claude_client import (
    get_prematch_analysis, get_news_impact,
    fallback_prematch
)
from app.scrapers.weather import get_weather
from app.scrapers.news_fetcher import get_team_news, get_demo_news
from app.utils.cricket_stats import get_team_form, get_head_to_head
from app.utils.venue_resolution import resolve_venue
from app.websocket.manager import manager
from app.websocket.live_loop import live_prediction_loop

router = APIRouter(prefix="/api/predict", tags=["predictions"])

# Track running live loops
_running_loops: set = set()


@router.get("/prematch")
async def prematch_prediction(
    team1: str = Query(...),
    team2: str = Query(...),
    venue: str = Query(...),
    date: str = Query(None),
    db: Session = Depends(get_db),
):
    """Full pre-match prediction with ML + Claude AI analysis."""
    # Find teams
    t1 = db.query(models.Team).filter(
        (models.Team.name.ilike(f"%{team1}%")) |
        (models.Team.short_name.ilike(f"%{team1}%"))
    ).first()
    t2 = db.query(models.Team).filter(
        (models.Team.name.ilike(f"%{team2}%")) |
        (models.Team.short_name.ilike(f"%{team2}%"))
    ).first()
    v = resolve_venue(db, venue)

    if not t1:
        raise HTTPException(404, f"Team '{team1}' not found")
    if not t2:
        raise HTTPException(404, f"Team '{team2}' not found")
    if not v:
        raise HTTPException(404, f"Venue '{venue}' not found")

    latest_season = db.query(models.PlayerSeasonStats.season).order_by(
        models.PlayerSeasonStats.season.desc()
    ).first()
    feature_season = latest_season[0] if latest_season and latest_season[0] else datetime.now().year - 1

    # Build ML features
    features = build_prematch_features(
        db, t1.id, t2.id, v.id, season=feature_season
    )
    ml_prob1, ml_prob2 = predict_prematch(features)

    # Get form and H2H
    form1 = get_team_form(db, t1.id)
    form2 = get_team_form(db, t2.id)
    h2h = get_head_to_head(db, t1.id, t2.id, v.id)

    # Get weather
    weather = await get_weather(v.city or "Mumbai")

    # Get news
    news_raw = await get_team_news(t1.name)
    if not news_raw:
        news_raw = get_demo_news(t1.name, t2.name)

    news_list = "\n".join(
        f"{i+1}. {n['title']}" for i, n in enumerate(news_raw[:8])
    )

    form1_str = "-".join(form1["last5"]) if form1["last5"] else "N/A"
    form2_str = "-".join(form2["last5"]) if form2["last5"] else "N/A"
    match_date = date or datetime.now().strftime("%Y-%m-%d")

    # Call Claude (or fallback)
    claude_result = await asyncio.to_thread(
        get_prematch_analysis,
        t1.name, t2.name, v.name, v.city or "Mumbai",
        match_date, form1_str, form2_str,
        h2h["total_matches"], h2h["team1_wins"], h2h["team2_wins"],
        h2h["venue_team1_wins"], h2h["venue_team2_wins"],
        v.avg_first_innings_score, v.chasing_win_pct,
        v.pace_wicket_pct, v.spin_wicket_pct,
        f"Avg: {round(ml_prob1/4, 1)}, SR: 130",
        f"Eco: 7.8, Wkts: 18",
        f"Avg: {round(ml_prob2/4, 1)}, SR: 128",
        f"Eco: 7.9, Wkts: 16",
        weather.get("temp", 32), weather.get("humidity", 65), weather.get("wind_speed", 15),
        news_list,
        ml_prob1, ml_prob2
    )

    if claude_result is None:
        claude_result = fallback_prematch(t1.name, t2.name, ml_prob1, ml_prob2)

    # Get news impact from Claude
    news_impact_result = await asyncio.to_thread(
        get_news_impact,
        t1.name, t2.name, v.name,
        claude_result.get("team1_win_probability", ml_prob1),
        claude_result.get("team2_win_probability", ml_prob2),
        news_list
    )

    news_impacts = []
    if news_impact_result and "news_impacts" in news_impact_result:
        news_impacts = [
            {
                "headline": ni.get("headline", ""),
                "affects_team": ni.get("affects_team", "both"),
                "category": ni.get("category", "other"),
                "probability_change": ni.get("probability_change", 0),
                "reason": ni.get("reason", "")
            }
            for ni in news_impact_result.get("news_impacts", [])[:6]
        ]

    return {
        "match_id": None,
        "team1": {"id": t1.id, "name": t1.name, "short_name": t1.short_name,
                  "home_city": t1.home_city, "primary_color": t1.primary_color,
                  "secondary_color": t1.secondary_color},
        "team2": {"id": t2.id, "name": t2.name, "short_name": t2.short_name,
                  "home_city": t2.home_city, "primary_color": t2.primary_color,
                  "secondary_color": t2.secondary_color},
        "venue": {"id": v.id, "name": v.name, "city": v.city,
                  "avg_first_innings_score": v.avg_first_innings_score,
                  "chasing_win_pct": v.chasing_win_pct,
                  "pace_wicket_pct": v.pace_wicket_pct,
                  "spin_wicket_pct": v.spin_wicket_pct},
        "team1_win_probability": claude_result.get("team1_win_probability", ml_prob1),
        "team2_win_probability": claude_result.get("team2_win_probability", ml_prob2),
        "confidence": claude_result.get("confidence", "medium"),
        "recommended_bat_first": claude_result.get("recommended_bat_first", t1.name),
        "key_factors": claude_result.get("key_factors", []),
        "player_to_watch": claude_result.get("player_to_watch", []),
        "match_preview": claude_result.get("match_preview", ""),
        "risk_factors": claude_result.get("risk_factors", []),
        "news_impact_summary": claude_result.get("news_impact_summary", ""),
        "news_impacts": news_impacts,
        "weather": weather,
        "team1_form": {
            "team": {"id": t1.id, "name": t1.name, "short_name": t1.short_name,
                     "home_city": t1.home_city, "primary_color": t1.primary_color,
                     "secondary_color": t1.secondary_color},
            **form1
        },
        "team2_form": {
            "team": {"id": t2.id, "name": t2.name, "short_name": t2.short_name,
                     "home_city": t2.home_city, "primary_color": t2.primary_color,
                     "secondary_color": t2.secondary_color},
            **form2
        },
        "h2h": h2h,
        "news_headlines": news_raw[:6],
    }


@router.get("/live/{match_id}")
def live_prediction_state(match_id: str, db: Session = Depends(get_db)):
    """Get current live prediction state for a match."""
    state = manager.match_states.get(match_id)
    if state:
        return state
    # Return initial state
    match = db.query(models.Match).filter(
        models.Match.id == int(match_id) if match_id.isdigit() else False
    ).first()
    if match and match.team1 and match.team2:
        return {
            "type": "initial",
            "match_id": match_id,
            "team1_name": match.team1.name,
            "team2_name": match.team2.name,
            "team1_win_prob": 50.0,
            "team2_win_prob": 50.0,
            "status": "waiting",
        }
    return {"type": "initial", "match_id": match_id, "status": "waiting"}
