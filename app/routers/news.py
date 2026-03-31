"""
News endpoints with Claude analysis
"""
import asyncio
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app import models
from app.scrapers.news_fetcher import get_team_news, get_demo_news
from app.ai.claude_client import get_news_impact

router = APIRouter(prefix="/api/news", tags=["news"])


@router.get("/{team_name}")
async def team_news(
    team_name: str,
    db: Session = Depends(get_db),
):
    """Get latest news for a team with AI analysis."""
    # Find team in DB
    team = db.query(models.Team).filter(
        (models.Team.name.ilike(f"%{team_name}%")) |
        (models.Team.short_name.ilike(f"%{team_name}%"))
    ).first()

    raw_news = await get_team_news(team_name)
    if not raw_news:
        raw_news = get_demo_news(team_name, "Opponent")

    # Claude impact analysis (best effort)
    news_list_str = "\n".join(
        f"{i+1}. {n['title']}" for i, n in enumerate(raw_news[:8])
    )
    impact = await asyncio.to_thread(
        get_news_impact,
        team_name, "Opponent", "Various venues",
        60.0, 40.0,
        news_list_str
    )

    return {
        "team": {"name": team_name},
        "articles": raw_news[:10],
        "ai_analysis": impact,
    }


@router.get("")
async def general_ipl_news():
    """Get general IPL news."""
    from app.scrapers.news_fetcher import fetch_google_news_rss
    current_year = datetime.now().year
    news = await fetch_google_news_rss(f"IPL {current_year}")
    if not news:
        news = get_demo_news("Mumbai Indians", "CSK")
    return {"articles": news[:10]}
