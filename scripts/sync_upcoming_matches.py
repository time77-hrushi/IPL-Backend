"""
Sync official IPL 2026 upcoming fixtures into the local SQLite database.

This keeps the app usable even when live scraping is unavailable.
"""
import asyncio
import os
import sys
from datetime import datetime

CURRENT_DIR = os.path.dirname(__file__)
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import models
from app.database import SessionLocal
from app.scrapers.upcoming_matches import fetch_official_upcoming_matches
from app.utils.venue_resolution import normalize_schedule_venue_label, resolve_venue


def _season_from_date(raw_date: str | None) -> int:
    if not raw_date:
        return datetime.now().year
    try:
        return datetime.fromisoformat(raw_date).year
    except Exception:
        return datetime.now().year


async def sync_upcoming_matches() -> int:
    fixtures = await fetch_official_upcoming_matches(limit=20)
    if not fixtures:
        print("No upcoming fixtures available from official source or cache.")
        return 0

    db = SessionLocal()
    synced = 0
    try:
        for fixture in fixtures:
            team1 = db.query(models.Team).filter(models.Team.name == fixture["team1"]).first()
            team2 = db.query(models.Team).filter(models.Team.name == fixture["team2"]).first()
            if not team1 or not team2:
                continue

            venue_name = normalize_schedule_venue_label(fixture.get("venue")) or "TBD"
            venue = resolve_venue(db, venue_name)
            if not venue:
                venue = models.Venue(
                    name=venue_name,
                    city=venue_name.split(",")[-1].strip() if "," in venue_name else None,
                )
                db.add(venue)
                db.flush()

            existing = db.query(models.Match).filter(
                models.Match.team1_id == team1.id,
                models.Match.team2_id == team2.id,
                models.Match.date == fixture.get("date"),
                models.Match.match_status == "scheduled",
            ).first()

            if existing:
                existing.venue_id = venue.id
                existing.season = _season_from_date(fixture.get("date"))
            else:
                db.add(models.Match(
                    season=_season_from_date(fixture.get("date")),
                    date=fixture.get("date"),
                    team1_id=team1.id,
                    team2_id=team2.id,
                    venue_id=venue.id,
                    match_status="scheduled",
                ))
            synced += 1

        db.commit()
        print(f"Synced {synced} upcoming fixtures into the database.")
        return synced
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(sync_upcoming_matches())
