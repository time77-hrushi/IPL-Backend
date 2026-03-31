"""
Helpers for resolving schedule-style venue labels to canonical venue rows.
"""
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app import models

VENUE_ALIASES = {
    "new chandigarh": "Maharaja Yadavindra Singh International Cricket Stadium, Mullanpur",
    "mullanpur": "Maharaja Yadavindra Singh International Cricket Stadium, Mullanpur",
    "mohali": "Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh",
    "bengaluru": "M Chinnaswamy Stadium, Bengaluru",
    "bangalore": "M Chinnaswamy Stadium, Bengaluru",
    "m chinnaswamy stadium": "M Chinnaswamy Stadium, Bengaluru",
    "m. chinnaswamy stadium": "M Chinnaswamy Stadium, Bengaluru",
    "mumbai": "Wankhede Stadium, Mumbai",
    "guwahati": "Barsapara Cricket Stadium, Guwahati",
    "delhi": "Arun Jaitley Stadium, Delhi",
    "lucknow": "Bharat Ratna Shri Atal Bihari Vajpayee Ekana Cricket Stadium, Lucknow",
    "hyderabad": "Rajiv Gandhi International Stadium, Hyderabad",
    "jaipur": "Sawai Mansingh Stadium, Jaipur",
    "ahmedabad": "Narendra Modi Stadium, Ahmedabad",
    "kolkata": "Eden Gardens, Kolkata",
    "chennai": "MA Chidambaram Stadium, Chennai",
    "dharamshala": "Himachal Pradesh Cricket Association Stadium, Dharamsala",
    "dharamsala": "Himachal Pradesh Cricket Association Stadium, Dharamsala",
    "raipur": "Shaheed Veer Narayan Singh International Stadium, Raipur",
}


def normalize_schedule_venue_label(value: str | None) -> str | None:
    if not value:
        return value
    text = value.strip()
    alias = VENUE_ALIASES.get(text.lower())
    return alias or text


def resolve_venue(db: Session, value: str | None):
    if not value:
        return None

    raw = value.strip()
    candidates = [raw]
    normalized = normalize_schedule_venue_label(raw)
    if normalized and normalized not in candidates:
        candidates.append(normalized)

    for candidate in candidates:
        venue = db.query(models.Venue).filter(models.Venue.name.ilike(candidate)).first()
        if venue:
            return venue

    for candidate in candidates:
        venue = db.query(models.Venue).filter(models.Venue.name.ilike(f"%{candidate}%")).first()
        if venue:
            return venue

    for candidate in candidates:
        venue = db.query(models.Venue).filter(
            or_(
                models.Venue.city.ilike(candidate),
                models.Venue.city.ilike(f"%{candidate}%"),
            )
        ).first()
        if venue:
            return venue

    return None
