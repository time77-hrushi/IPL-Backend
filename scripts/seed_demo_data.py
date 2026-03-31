"""
Seed the SQLite database with realistic IPL demo data.
Run this before starting the server for the first time.

Usage: python scripts/seed_demo_data.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import init_db, SessionLocal
from app import models
from datetime import datetime, timedelta
import random

random.seed(42)
CURRENT_YEAR = datetime.now().year


IPL_TEAMS = [
    {"name": "Mumbai Indians",               "short_name": "MI",   "home_city": "Mumbai",    "primary_color": "#004BA0", "secondary_color": "#D4AF37"},
    {"name": "Chennai Super Kings",          "short_name": "CSK",  "home_city": "Chennai",   "primary_color": "#FFFF3C", "secondary_color": "#0081E9"},
    {"name": "Royal Challengers Bengaluru",  "short_name": "RCB",  "home_city": "Bengaluru", "primary_color": "#EC1C24", "secondary_color": "#000000"},
    {"name": "Kolkata Knight Riders",        "short_name": "KKR",  "home_city": "Kolkata",   "primary_color": "#3A225D", "secondary_color": "#B3A123"},
    {"name": "Delhi Capitals",               "short_name": "DC",   "home_city": "Delhi",     "primary_color": "#0078BC", "secondary_color": "#EF1B23"},
    {"name": "Punjab Kings",                 "short_name": "PBKS", "home_city": "Mohali",    "primary_color": "#ED1B24", "secondary_color": "#A7A9AC"},
    {"name": "Rajasthan Royals",             "short_name": "RR",   "home_city": "Jaipur",    "primary_color": "#E4003A", "secondary_color": "#2542A3"},
    {"name": "Sunrisers Hyderabad",          "short_name": "SRH",  "home_city": "Hyderabad", "primary_color": "#F7A721", "secondary_color": "#E8461F"},
    {"name": "Gujarat Titans",               "short_name": "GT",   "home_city": "Ahmedabad", "primary_color": "#1C1C5B", "secondary_color": "#C69B3D"},
    {"name": "Lucknow Super Giants",         "short_name": "LSG",  "home_city": "Lucknow",   "primary_color": "#A72056", "secondary_color": "#FFFFFF"},
]

IPL_VENUES = [
    {"name": "Wankhede Stadium",            "city": "Mumbai",    "avg_first_innings_score": 172.4, "chasing_win_pct": 48.2, "pace_wicket_pct": 58.3, "spin_wicket_pct": 41.7},
    {"name": "MA Chidambaram Stadium",      "city": "Chennai",   "avg_first_innings_score": 158.6, "chasing_win_pct": 44.1, "pace_wicket_pct": 42.5, "spin_wicket_pct": 57.5},
    {"name": "M. Chinnaswamy Stadium",      "city": "Bengaluru", "avg_first_innings_score": 178.9, "chasing_win_pct": 52.3, "pace_wicket_pct": 55.1, "spin_wicket_pct": 44.9},
    {"name": "Eden Gardens",               "city": "Kolkata",   "avg_first_innings_score": 162.3, "chasing_win_pct": 46.7, "pace_wicket_pct": 50.8, "spin_wicket_pct": 49.2},
    {"name": "Arun Jaitley Stadium",        "city": "Delhi",     "avg_first_innings_score": 168.7, "chasing_win_pct": 50.5, "pace_wicket_pct": 56.2, "spin_wicket_pct": 43.8},
    {"name": "Punjab Cricket Association Stadium", "city": "Mohali", "avg_first_innings_score": 165.2, "chasing_win_pct": 49.8, "pace_wicket_pct": 59.4, "spin_wicket_pct": 40.6},
    {"name": "Sawai Mansingh Stadium",      "city": "Jaipur",   "avg_first_innings_score": 160.4, "chasing_win_pct": 47.3, "pace_wicket_pct": 48.6, "spin_wicket_pct": 51.4},
    {"name": "Rajiv Gandhi International Stadium", "city": "Hyderabad", "avg_first_innings_score": 164.8, "chasing_win_pct": 51.1, "pace_wicket_pct": 53.7, "spin_wicket_pct": 46.3},
    {"name": "Narendra Modi Stadium",       "city": "Ahmedabad", "avg_first_innings_score": 175.3, "chasing_win_pct": 53.2, "pace_wicket_pct": 57.9, "spin_wicket_pct": 42.1},
    {"name": "BRSABV Ekana Cricket Stadium","city": "Lucknow",  "avg_first_innings_score": 163.1, "chasing_win_pct": 48.9, "pace_wicket_pct": 52.4, "spin_wicket_pct": 47.6},
]

# Players: (name, role, batting_style, bowling_style)
PLAYERS_BY_TEAM = {
    "Mumbai Indians": [
        ("Rohit Sharma", "batsman", "right", None),
        ("Ishan Kishan", "wicketkeeper", "left", None),
        ("Suryakumar Yadav", "batsman", "right", None),
        ("Hardik Pandya", "allrounder", "right", "medium"),
        ("Tilak Varma", "batsman", "left", None),
        ("Tim David", "batsman", "right", None),
        ("Jasprit Bumrah", "bowler", "right", "pace"),
        ("Piyush Chawla", "bowler", "right", "leg-spin"),
        ("Gerald Coetzee", "bowler", "right", "pace"),
        ("Nuwan Thushara", "bowler", "right", "pace"),
        ("Shreyas Gopal", "bowler", "right", "leg-spin"),
    ],
    "Chennai Super Kings": [
        ("MS Dhoni", "wicketkeeper", "right", None),
        ("Ruturaj Gaikwad", "batsman", "right", None),
        ("Shivam Dube", "allrounder", "left", "medium"),
        ("Ajinkya Rahane", "batsman", "right", None),
        ("Ravindra Jadeja", "allrounder", "left", "left-arm-spin"),
        ("Moeen Ali", "allrounder", "left", "off-spin"),
        ("Deepak Chahar", "bowler", "right", "medium"),
        ("Tushar Deshpande", "bowler", "right", "pace"),
        ("Matheesha Pathirana", "bowler", "right", "pace"),
        ("Shardul Thakur", "allrounder", "right", "medium"),
        ("Rachin Ravindra", "allrounder", "left", "off-spin"),
    ],
    "Royal Challengers Bengaluru": [
        ("Virat Kohli", "batsman", "right", None),
        ("Faf du Plessis", "batsman", "right", None),
        ("Glenn Maxwell", "allrounder", "right", "off-spin"),
        ("Rajat Patidar", "batsman", "right", None),
        ("Dinesh Karthik", "wicketkeeper", "right", None),
        ("Cameron Green", "allrounder", "right", "medium"),
        ("Mohammed Siraj", "bowler", "right", "pace"),
        ("Reece Topley", "bowler", "left", "pace"),
        ("Yuzvendra Chahal", "bowler", "right", "leg-spin"),
        ("Karn Sharma", "bowler", "right", "leg-spin"),
        ("Tom Curran", "allrounder", "right", "medium"),
    ],
    "Kolkata Knight Riders": [
        ("Shreyas Iyer", "batsman", "right", None),
        ("Jason Roy", "batsman", "right", None),
        ("Sunil Narine", "allrounder", "left", "off-spin"),
        ("Andre Russell", "allrounder", "right", "pace"),
        ("Nitish Rana", "batsman", "left", None),
        ("Phil Salt", "wicketkeeper", "right", None),
        ("Varun Chakravarthy", "bowler", "right", "mystery-spin"),
        ("Harshit Rana", "bowler", "right", "pace"),
        ("Mitchell Starc", "bowler", "left", "pace"),
        ("Venkatesh Iyer", "allrounder", "left", "medium"),
        ("Rinku Singh", "batsman", "left", None),
    ],
    "Delhi Capitals": [
        ("David Warner", "batsman", "left", None),
        ("Prithvi Shaw", "batsman", "right", None),
        ("Rishabh Pant", "wicketkeeper", "left", None),
        ("Axar Patel", "allrounder", "left", "left-arm-spin"),
        ("Mitchell Marsh", "allrounder", "right", "medium"),
        ("Jake Fraser-McGurk", "batsman", "right", None),
        ("Kuldeep Yadav", "bowler", "left", "chinaman"),
        ("Anrich Nortje", "bowler", "right", "pace"),
        ("Ishant Sharma", "bowler", "right", "pace"),
        ("Khaleel Ahmed", "bowler", "left", "pace"),
        ("Tristan Stubbs", "batsman", "right", None),
    ],
    "Punjab Kings": [
        ("Shikhar Dhawan", "batsman", "left", None),
        ("Jonny Bairstow", "wicketkeeper", "right", None),
        ("Liam Livingstone", "allrounder", "right", "leg-spin"),
        ("Sam Curran", "allrounder", "left", "medium"),
        ("Jitesh Sharma", "batsman", "right", None),
        ("Rilee Rossouw", "batsman", "left", None),
        ("Kagiso Rabada", "bowler", "right", "pace"),
        ("Arshdeep Singh", "bowler", "left", "pace"),
        ("Nathan Ellis", "bowler", "right", "pace"),
        ("Rahul Chahar", "bowler", "right", "leg-spin"),
        ("Harpreet Brar", "allrounder", "left", "left-arm-spin"),
    ],
    "Rajasthan Royals": [
        ("Sanju Samson", "wicketkeeper", "right", None),
        ("Jos Buttler", "batsman", "right", None),
        ("Yashasvi Jaiswal", "batsman", "left", None),
        ("Shimron Hetmyer", "batsman", "left", None),
        ("Ravichandran Ashwin", "allrounder", "right", "off-spin"),
        ("Trent Boult", "bowler", "left", "pace"),
        ("Yuzvendra Chahal", "bowler", "right", "leg-spin"),
        ("Sandeep Sharma", "bowler", "right", "medium"),
        ("Devdutt Padikkal", "batsman", "left", None),
        ("Dhruv Jurel", "wicketkeeper", "right", None),
        ("Riyan Parag", "allrounder", "right", "off-spin"),
    ],
    "Sunrisers Hyderabad": [
        ("David Warner", "batsman", "left", None),
        ("Kane Williamson", "batsman", "right", None),
        ("Heinrich Klaasen", "wicketkeeper", "right", None),
        ("Aiden Markram", "allrounder", "right", "off-spin"),
        ("Abhishek Sharma", "allrounder", "left", "left-arm-spin"),
        ("Travis Head", "batsman", "left", None),
        ("Bhuvneshwar Kumar", "bowler", "right", "medium"),
        ("T Natarajan", "bowler", "left", "pace"),
        ("Pat Cummins", "allrounder", "right", "pace"),
        ("Shahbaz Ahmed", "allrounder", "left", "left-arm-spin"),
        ("Mayank Markande", "bowler", "right", "leg-spin"),
    ],
    "Gujarat Titans": [
        ("Shubman Gill", "batsman", "right", None),
        ("Hardik Pandya", "allrounder", "right", "medium"),
        ("David Miller", "batsman", "left", None),
        ("Wriddhiman Saha", "wicketkeeper", "right", None),
        ("Vijay Shankar", "allrounder", "right", "medium"),
        ("Rashid Khan", "allrounder", "right", "leg-spin"),
        ("Mohammed Shami", "bowler", "right", "pace"),
        ("Alzarri Joseph", "bowler", "right", "pace"),
        ("Noor Ahmad", "bowler", "left", "chinaman"),
        ("B Sai Sudharsan", "batsman", "left", None),
        ("Rahul Tewatia", "allrounder", "right", "leg-spin"),
    ],
    "Lucknow Super Giants": [
        ("KL Rahul", "wicketkeeper", "right", None),
        ("Quinton de Kock", "wicketkeeper", "left", None),
        ("Marcus Stoinis", "allrounder", "right", "medium"),
        ("Nicholas Pooran", "batsman", "left", None),
        ("Kyle Mayers", "allrounder", "left", "medium"),
        ("Deepak Hooda", "allrounder", "right", "off-spin"),
        ("Mark Wood", "bowler", "right", "pace"),
        ("Ravi Bishnoi", "bowler", "right", "leg-spin"),
        ("Mohsin Khan", "bowler", "left", "pace"),
        ("Krunal Pandya", "allrounder", "left", "left-arm-spin"),
        ("Avesh Khan", "bowler", "right", "pace"),
    ],
}

# Realistic season stats per player (avg, sr, wickets, economy)
PLAYER_BATTING_STATS = {
    "Rohit Sharma": (31.2, 138.5, 0, 0),
    "Virat Kohli": (44.8, 130.2, 0, 0),
    "Suryakumar Yadav": (38.4, 162.5, 0, 0),
    "Jasprit Bumrah": (4.2, 90.0, 20, 6.8),
    "MS Dhoni": (28.1, 155.3, 0, 0),
    "Ruturaj Gaikwad": (34.6, 134.8, 0, 0),
    "Ravindra Jadeja": (26.4, 148.2, 12, 7.2),
    "Rashid Khan": (18.5, 155.7, 18, 6.4),
    "KL Rahul": (41.2, 132.6, 0, 0),
    "Yashasvi Jaiswal": (40.1, 158.9, 0, 0),
    "Mohammed Siraj": (6.1, 85.0, 17, 8.4),
    "Kagiso Rabada": (7.4, 92.0, 19, 7.8),
    "Andre Russell": (29.5, 178.4, 14, 9.1),
    "Shubman Gill": (38.7, 136.5, 0, 0),
    "Travis Head": (42.3, 161.8, 0, 0),
    "Quinton de Kock": (36.8, 145.2, 0, 0),
}


def get_player_stats(name):
    defaults = (25.0, 130.0, 8, 8.5)
    return PLAYER_BATTING_STATS.get(name, defaults)


# Upcoming IPL matches for the current year
UPCOMING_MATCHES = [
    ("Mumbai Indians", "Chennai Super Kings", "Wankhede Stadium", f"{CURRENT_YEAR}-04-15"),
    ("Royal Challengers Bengaluru", "Kolkata Knight Riders", "M. Chinnaswamy Stadium", f"{CURRENT_YEAR}-04-16"),
    ("Delhi Capitals", "Punjab Kings", "Arun Jaitley Stadium", f"{CURRENT_YEAR}-04-17"),
    ("Rajasthan Royals", "Sunrisers Hyderabad", "Sawai Mansingh Stadium", f"{CURRENT_YEAR}-04-18"),
    ("Gujarat Titans", "Lucknow Super Giants", "Narendra Modi Stadium", f"{CURRENT_YEAR}-04-19"),
    ("Mumbai Indians", "Royal Challengers Bengaluru", "Wankhede Stadium", f"{CURRENT_YEAR}-04-21"),
    ("Chennai Super Kings", "Kolkata Knight Riders", "MA Chidambaram Stadium", f"{CURRENT_YEAR}-04-22"),
    ("Punjab Kings", "Rajasthan Royals", "Punjab Cricket Association Stadium", f"{CURRENT_YEAR}-04-23"),
    ("Kolkata Knight Riders", "Mumbai Indians", "Eden Gardens", f"{CURRENT_YEAR}-04-25"),
    ("Sunrisers Hyderabad", "Gujarat Titans", "Rajiv Gandhi International Stadium", f"{CURRENT_YEAR}-04-26"),
]

# Historical completed matches for training
HISTORICAL_MATCHES = [
    ("Mumbai Indians", "Chennai Super Kings", "Wankhede Stadium", "MI", 2023),
    ("Royal Challengers Bengaluru", "Kolkata Knight Riders", "M. Chinnaswamy Stadium", "KKR", 2023),
    ("Delhi Capitals", "Rajasthan Royals", "Arun Jaitley Stadium", "RR", 2023),
    ("Mumbai Indians", "Royal Challengers Bengaluru", "Wankhede Stadium", "MI", 2023),
    ("Chennai Super Kings", "Sunrisers Hyderabad", "MA Chidambaram Stadium", "CSK", 2023),
    ("Kolkata Knight Riders", "Delhi Capitals", "Eden Gardens", "KKR", 2023),
    ("Rajasthan Royals", "Punjab Kings", "Sawai Mansingh Stadium", "RR", 2023),
    ("Gujarat Titans", "Lucknow Super Giants", "Narendra Modi Stadium", "GT", 2023),
    ("Mumbai Indians", "Rajasthan Royals", "Wankhede Stadium", "RR", 2023),
    ("Chennai Super Kings", "Kolkata Knight Riders", "MA Chidambaram Stadium", "CSK", 2023),
    ("Royal Challengers Bengaluru", "Delhi Capitals", "M. Chinnaswamy Stadium", "RCB", 2022),
    ("Punjab Kings", "Mumbai Indians", "Punjab Cricket Association Stadium", "MI", 2022),
    ("Sunrisers Hyderabad", "Rajasthan Royals", "Rajiv Gandhi International Stadium", "RR", 2022),
    ("Gujarat Titans", "Chennai Super Kings", "Narendra Modi Stadium", "GT", 2022),
    ("Kolkata Knight Riders", "Lucknow Super Giants", "Eden Gardens", "LSG", 2022),
    ("Mumbai Indians", "Delhi Capitals", "Wankhede Stadium", "DC", 2022),
    ("Royal Challengers Bengaluru", "Rajasthan Royals", "M. Chinnaswamy Stadium", "RCB", 2022),
    ("Chennai Super Kings", "Punjab Kings", "MA Chidambaram Stadium", "CSK", 2022),
    ("Kolkata Knight Riders", "Sunrisers Hyderabad", "Eden Gardens", "KKR", 2022),
    ("Gujarat Titans", "Delhi Capitals", "Narendra Modi Stadium", "GT", 2022),
]


def seed(db):
    print("🏏 Seeding PitchIQ demo data...")

    # ── Teams ─────────────────────────────────────────────────────────
    team_map = {}
    for t in IPL_TEAMS:
        existing = db.query(models.Team).filter_by(short_name=t["short_name"]).first()
        if not existing:
            team = models.Team(**t)
            db.add(team)
            db.flush()
            team_map[t["short_name"]] = team
        else:
            team_map[t["short_name"]] = existing
    db.commit()
    print(f"  ✓ {len(team_map)} teams seeded")

    # Build name lookup
    team_name_map = {t.name: t for t in db.query(models.Team).all()}

    # ── Venues ────────────────────────────────────────────────────────
    venue_map = {}
    for v in IPL_VENUES:
        existing = db.query(models.Venue).filter_by(name=v["name"]).first()
        if not existing:
            venue = models.Venue(**v)
            db.add(venue)
            db.flush()
            venue_map[v["name"]] = venue
        else:
            venue_map[v["name"]] = existing
    db.commit()
    print(f"  ✓ {len(venue_map)} venues seeded")

    # ── Players ───────────────────────────────────────────────────────
    player_map = {}
    for team_name, players in PLAYERS_BY_TEAM.items():
        team = team_name_map.get(team_name)
        if not team:
            continue
        for (pname, role, bat_style, bowl_style) in players:
            existing = db.query(models.Player).filter_by(name=pname, team_id=team.id).first()
            if not existing:
                player = models.Player(
                    name=pname, team_id=team.id,
                    role=role, batting_style=bat_style,
                    bowling_style=bowl_style
                )
                db.add(player)
                db.flush()
                player_map[pname] = player
            else:
                player_map[pname] = existing
    db.commit()
    print(f"  ✓ {len(player_map)} players seeded")

    # ── Player Season Stats ───────────────────────────────────────────
    for pname, player in player_map.items():
        for season in [2022, 2023, 2024]:
            existing = db.query(models.PlayerSeasonStats).filter_by(
                player_id=player.id, season=season
            ).first()
            if not existing:
                avg, sr, wkts, eco = get_player_stats(pname)
                matches = random.randint(10, 16)
                runs = int(avg * random.uniform(0.8, 1.2) * random.randint(5, 12))
                balls = int(runs / sr * 100) if sr > 0 else 0
                db.add(models.PlayerSeasonStats(
                    player_id=player.id,
                    team_id=player.team_id,
                    season=season,
                    matches=matches,
                    runs=runs,
                    balls_faced=balls,
                    avg=round(avg * random.uniform(0.85, 1.15), 1),
                    strike_rate=round(sr * random.uniform(0.9, 1.1), 1),
                    wickets=random.randint(max(0, wkts-5), wkts+5) if wkts > 0 else 0,
                    economy=round(eco * random.uniform(0.9, 1.1), 2) if eco > 0 else 0,
                    matches_bowled=matches if wkts > 0 else 0,
                ))
    db.commit()
    print("  ✓ Player season stats seeded")

    # ── Historical Matches ────────────────────────────────────────────
    short_map = {t.name: t for t in db.query(models.Team).all()}
    # Build short_name lookup too
    for t in db.query(models.Team).all():
        short_map[t.short_name] = t

    match_count = 0
    for (t1_name, t2_name, venue_name, winner_short, season) in HISTORICAL_MATCHES:
        t1 = short_map.get(t1_name)
        t2 = short_map.get(t2_name)
        v = venue_map.get(venue_name)
        winner = short_map.get(winner_short)
        if not all([t1, t2, v, winner]):
            continue

        date = f"{season}-0{random.randint(3,5)}-{random.randint(10, 28):02d}"
        toss_winner = random.choice([t1, t2])
        win_type = random.choice(["runs", "wickets"])
        win_margin = random.randint(5, 45) if win_type == "runs" else random.randint(1, 8)

        match = models.Match(
            season=season,
            date=date,
            team1_id=t1.id,
            team2_id=t2.id,
            venue_id=v.id,
            toss_winner_id=toss_winner.id,
            toss_decision=random.choice(["bat", "field"]),
            winner_id=winner.id,
            win_margin=win_margin,
            win_type=win_type,
            match_status="completed",
        )
        db.add(match)
        match_count += 1
    db.commit()
    print(f"  ✓ {match_count} historical matches seeded")

    # ── Upcoming Matches (current IPL season) ─────────────────────────
    upcoming_count = 0
    for (t1_name, t2_name, venue_name, date) in UPCOMING_MATCHES:
        t1 = short_map.get(t1_name)
        t2 = short_map.get(t2_name)
        v = venue_map.get(venue_name)
        if not all([t1, t2, v]):
            continue
        existing = db.query(models.Match).filter_by(
            team1_id=t1.id, team2_id=t2.id, date=date
        ).first()
        if not existing:
            match = models.Match(
                season=CURRENT_YEAR,
                date=date,
                team1_id=t1.id,
                team2_id=t2.id,
                venue_id=v.id,
                match_status="scheduled",
            )
            db.add(match)
            upcoming_count += 1
    db.commit()
    print(f"  ✓ {upcoming_count} upcoming {CURRENT_YEAR} matches seeded")

    # ── H2H Table ────────────────────────────────────────────────────
    teams_list = list(short_map.values())
    seen = set()
    for t1 in teams_list:
        for t2 in teams_list:
            if t1.id >= t2.id:
                continue
            key = (min(t1.id, t2.id), max(t1.id, t2.id))
            if key in seen:
                continue
            seen.add(key)
            total = random.randint(15, 35)
            t1_wins = random.randint(6, total - 4)
            existing = db.query(models.HeadToHead).filter_by(
                team1_id=t1.id, team2_id=t2.id
            ).first()
            if not existing:
                db.add(models.HeadToHead(
                    team1_id=t1.id, team2_id=t2.id,
                    total_matches=total,
                    team1_wins=t1_wins,
                    team2_wins=total - t1_wins,
                ))
    db.commit()
    print("  ✓ Head-to-head records seeded")

    print("\n✅ Demo data seeded successfully!")
    print("   Run: uvicorn app.main:app --reload --port 8000")


if __name__ == "__main__":
    init_db()
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()
