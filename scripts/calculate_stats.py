"""
Pre-calculate venue and head-to-head stats from loaded match data.
Run after load_data.py.

Usage: python scripts/calculate_stats.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app import models


def calculate_venue_stats(db):
    venues = db.query(models.Venue).all()
    updated = 0
    for venue in venues:
        matches = db.query(models.Match).filter(
            models.Match.venue_id == venue.id,
            models.Match.match_status == "completed"
        ).all()
        if not matches:
            continue

        # Chasing win %: if toss decision = field and winner = toss_winner → chasing win
        chasing_wins = sum(
            1 for m in matches
            if m.toss_decision == "field" and m.winner_id == m.toss_winner_id
        )
        batting_wins = len(matches) - chasing_wins
        venue.chasing_win_pct = round(chasing_wins / len(matches) * 100, 1)

        # Approximate avg first innings from win margins
        run_wins = [m for m in matches if m.win_type == "runs"]
        if run_wins:
            avg_margin = sum(m.win_margin or 0 for m in run_wins) / len(run_wins)
            venue.avg_first_innings_score = round(160 + avg_margin * 0.5, 1)

        updated += 1

    db.commit()
    print(f"  ✓ Updated stats for {updated} venues")


def calculate_h2h(db):
    teams = db.query(models.Team).all()
    count = 0
    for i, t1 in enumerate(teams):
        for t2 in teams[i+1:]:
            matches = db.query(models.Match).filter(
                ((models.Match.team1_id == t1.id) & (models.Match.team2_id == t2.id)) |
                ((models.Match.team1_id == t2.id) & (models.Match.team2_id == t1.id)),
                models.Match.match_status == "completed",
                models.Match.winner_id.isnot(None)
            ).all()

            if not matches:
                continue

            t1_wins = sum(1 for m in matches if m.winner_id == t1.id)
            t2_wins = len(matches) - t1_wins

            existing = db.query(models.HeadToHead).filter_by(
                team1_id=t1.id, team2_id=t2.id
            ).first()
            if existing:
                existing.total_matches = len(matches)
                existing.team1_wins = t1_wins
                existing.team2_wins = t2_wins
            else:
                db.add(models.HeadToHead(
                    team1_id=t1.id, team2_id=t2.id,
                    total_matches=len(matches),
                    team1_wins=t1_wins, team2_wins=t2_wins,
                ))
            count += 1

    db.commit()
    print(f"  ✓ Calculated H2H for {count} team pairs")


if __name__ == "__main__":
    db = SessionLocal()
    try:
        print("📊 Calculating venue stats...")
        calculate_venue_stats(db)
        print("📊 Calculating head-to-head records...")
        calculate_h2h(db)
        print("✅ Stats calculated!")
    finally:
        db.close()
