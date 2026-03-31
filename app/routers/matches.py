"""
Match-related endpoints
"""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.database import get_db
from app import models, schemas
from app.scrapers.upcoming_matches import fetch_official_upcoming_matches

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.get("", response_model=List[schemas.MatchBase])
def list_matches(
    db: Session = Depends(get_db),
    season: Optional[int] = Query(None),
    limit: int = Query(20, le=50),
):
    """List all matches, optionally filtered by season."""
    query = db.query(models.Match)
    if season:
        query = query.filter(models.Match.season == season)
    matches = query.order_by(models.Match.date.desc()).limit(limit).all()
    return matches


@router.get("/live")
def live_matches(db: Session = Depends(get_db)):
    """Get currently live matches."""
    matches = db.query(models.Match).filter(
        models.Match.match_status == "live"
    ).all()
    return {
        "matches": [
            {
                "id": match.id,
                "match_id": f"{match.team1.name.replace(' ', '_')}_vs_{match.team2.name.replace(' ', '_')}",
                "team1": match.team1.name if match.team1 else "Team 1",
                "team2": match.team2.name if match.team2 else "Team 2",
                "venue": match.venue.name if match.venue else None,
                "date": match.date,
                "status": match.match_status,
            }
            for match in matches
        ]
    }


@router.get("/upcoming")
async def upcoming_matches(db: Session = Depends(get_db)):
    """Get upcoming scheduled matches."""
    today = datetime.now().strftime("%Y-%m-%d")
    db_matches = db.query(models.Match).filter(
        models.Match.match_status == "scheduled",
        models.Match.date >= today,
    ).order_by(models.Match.date.asc()).limit(10).all()

    if db_matches:
        return {
            "matches": [
                {
                    "id": match.id,
                    "match_id": f"{match.team1.name.replace(' ', '_')}_vs_{match.team2.name.replace(' ', '_')}" if match.team1 and match.team2 else str(match.id),
                    "team1": match.team1.name if match.team1 else "Team 1",
                    "team2": match.team2.name if match.team2 else "Team 2",
                    "venue": match.venue.name if match.venue else None,
                    "date": match.date,
                    "status": match.match_status,
                    "source": "database",
                }
                for match in db_matches
            ]
        }

    official_matches = await fetch_official_upcoming_matches(limit=8)
    return {"matches": official_matches}


@router.get("/today")
async def today_matches(db: Session = Depends(get_db)):
    """Get matches scheduled for the current local date."""
    today = datetime.now().strftime("%Y-%m-%d")
    matches = db.query(models.Match).filter(
        models.Match.match_status == "scheduled",
        models.Match.date.like(f"{today}%"),
    ).order_by(models.Match.date.asc()).all()
    return {
        "date": today,
        "matches": [
            {
                "id": match.id,
                "match_id": f"{match.team1.name.replace(' ', '_')}_vs_{match.team2.name.replace(' ', '_')}" if match.team1 and match.team2 else str(match.id),
                "team1": match.team1.name if match.team1 else "Team 1",
                "team2": match.team2.name if match.team2 else "Team 2",
                "venue": match.venue.name if match.venue else None,
                "date": match.date,
                "status": match.match_status,
                "source": "database",
            }
            for match in matches
        ],
    }


@router.get("/{match_id}", response_model=schemas.MatchBase)
def get_match(match_id: int, db: Session = Depends(get_db)):
    """Get a single match by ID."""
    match = db.query(models.Match).get(match_id)
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    return match
