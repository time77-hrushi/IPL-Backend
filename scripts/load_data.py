"""
Load production IPL source files into SQLite.

Primary sources:
- data/raw/matches.csv
- data/raw/deliveries.csv

Optional enrichments:
- data/external/Players.xlsx
- data/external/IPL2025Batters.csv
- data/external/IPL2025Bowlers.csv

Usage: python3 scripts/load_data.py
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
from sqlalchemy import delete

from app import models
from app.database import Base, SessionLocal, engine

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
EXTERNAL_DIR = os.path.join(BASE_DIR, "data", "external")

TEAM_NAME_MAP = {
    "Mumbai Indians": "Mumbai Indians",
    "MI": "Mumbai Indians",
    "Chennai Super Kings": "Chennai Super Kings",
    "CSK": "Chennai Super Kings",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Royal Challengers Bengaluru": "Royal Challengers Bengaluru",
    "RCB": "Royal Challengers Bengaluru",
    "Kolkata Knight Riders": "Kolkata Knight Riders",
    "KKR": "Kolkata Knight Riders",
    "Delhi Capitals": "Delhi Capitals",
    "Delhi Daredevils": "Delhi Capitals",
    "DC": "Delhi Capitals",
    "Punjab Kings": "Punjab Kings",
    "Kings XI Punjab": "Punjab Kings",
    "PBKS": "Punjab Kings",
    "KXIP": "Punjab Kings",
    "Rajasthan Royals": "Rajasthan Royals",
    "RR": "Rajasthan Royals",
    "Sunrisers Hyderabad": "Sunrisers Hyderabad",
    "SRH": "Sunrisers Hyderabad",
    "Gujarat Titans": "Gujarat Titans",
    "GT": "Gujarat Titans",
    "Lucknow Super Giants": "Lucknow Super Giants",
    "LSG": "Lucknow Super Giants",
    "Rising Pune Supergiant": "Rising Pune Supergiant",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
    "Pune Warriors": "Pune Warriors",
    "Kochi Tuskers Kerala": "Kochi Tuskers Kerala",
    "Deccan Chargers": "Deccan Chargers",
}

TEAM_META = {
    "Mumbai Indians": ("MI", "Mumbai"),
    "Chennai Super Kings": ("CSK", "Chennai"),
    "Royal Challengers Bengaluru": ("RCB", "Bengaluru"),
    "Kolkata Knight Riders": ("KKR", "Kolkata"),
    "Delhi Capitals": ("DC", "Delhi"),
    "Punjab Kings": ("PBKS", "Mohali"),
    "Rajasthan Royals": ("RR", "Jaipur"),
    "Sunrisers Hyderabad": ("SRH", "Hyderabad"),
    "Gujarat Titans": ("GT", "Ahmedabad"),
    "Lucknow Super Giants": ("LSG", "Lucknow"),
    "Rising Pune Supergiant": ("RPS", "Pune"),
    "Pune Warriors": ("PW", "Pune"),
    "Kochi Tuskers Kerala": ("KTK", "Kochi"),
    "Deccan Chargers": ("DCG", "Hyderabad"),
}

NON_BOWLER_DISMISSALS = {
    "run out",
    "retired hurt",
    "retired out",
    "obstructing the field",
}


def canonical_team_name(name):
    if pd.isna(name) or name is None:
        return None
    text = str(name).strip()
    return TEAM_NAME_MAP.get(text, text)


def infer_city(venue_name, fallback="India"):
    if not venue_name or pd.isna(venue_name):
        return fallback
    venue_text = str(venue_name)
    if "," in venue_text:
        return venue_text.split(",")[-1].strip()
    return fallback


def parse_season(value):
    if pd.isna(value) or value is None:
        return None
    text = str(value).strip()
    if "/" in text:
        left, right = text.split("/", 1)
        left = left.strip()
        right = right.strip()
        if len(right) == 2 and len(left) >= 2:
            return int(left[:2] + right)
        if right.isdigit():
            return int(right)
    four_digit = re.findall(r"\d{4}", text)
    if four_digit:
        return int(four_digit[-1])
    digits = re.findall(r"\d+", text)
    return int(digits[-1]) if digits else None


def normalize_batting_style(value):
    if pd.isna(value) or not value:
        return None
    text = str(value).lower()
    if "left" in text:
        return "left"
    if "right" in text:
        return "right"
    return None


def normalize_bowling_style(value):
    if pd.isna(value) or not value:
        return None
    text = str(value).lower()
    if "leg" in text:
        return "leg-spin"
    if "off" in text:
        return "off-spin"
    if "orthodox" in text or "slow left-arm" in text:
        return "left-arm-spin"
    if "chinaman" in text:
        return "chinaman"
    if "medium" in text:
        return "medium"
    if "fast" in text or "pace" in text:
        return "pace"
    return text


def safe_int(value, default=0):
    if pd.isna(value) or value is None or value == "":
        return default
    try:
        return int(float(str(value).replace("*", "")))
    except Exception:
        return default


def safe_float(value, default=0.0):
    if pd.isna(value) or value is None or value == "":
        return default
    try:
        return float(str(value).replace("*", ""))
    except Exception:
        return default


def build_player_metadata():
    path = os.path.join(EXTERNAL_DIR, "Players.xlsx")
    if not os.path.exists(path):
        return {}

    df = pd.read_excel(path)
    metadata = {}
    for _, row in df.iterrows():
        name = str(row.get("Player_Name", "")).strip()
        if not name:
            continue
        metadata[name] = {
            "batting_style": normalize_batting_style(row.get("Batting_Hand")),
            "bowling_style": normalize_bowling_style(row.get("Bowling_Skill")),
        }
    return metadata


def build_current_team_map(deliveries_df, matches_df, batters_2025, bowlers_2025):
    match_meta = matches_df[["id", "season_year"]].copy()
    merged = deliveries_df.merge(match_meta, left_on="match_id", right_on="id", how="left")

    affiliation_rows = []
    for player_col, team_col in [("batter", "batting_team"), ("non_striker", "batting_team"), ("bowler", "bowling_team")]:
        subset = merged[[player_col, team_col, "season_year"]].dropna()
        subset.columns = ["player_name", "team_name", "season_year"]
        affiliation_rows.append(subset)

    affiliations = pd.concat(affiliation_rows, ignore_index=True)
    affiliations["team_name"] = affiliations["team_name"].map(canonical_team_name)
    affiliations = affiliations.dropna(subset=["player_name", "team_name", "season_year"])

    grouped = (
        affiliations
        .groupby(["player_name", "team_name", "season_year"])
        .size()
        .reset_index(name="appearances")
        .sort_values(["player_name", "season_year", "appearances"], ascending=[True, False, False])
    )

    current_team = {}
    for _, row in grouped.iterrows():
        current_team.setdefault(row["player_name"], row["team_name"])

    for df in [batters_2025, bowlers_2025]:
        if df.empty:
            continue
        for _, row in df.iterrows():
            name = str(row.get("Player Name", "")).strip()
            team = canonical_team_name(row.get("Team"))
            if name and team:
                current_team[name] = team

    return current_team


def load_data():
    matches_path = os.path.join(RAW_DIR, "matches.csv")
    deliveries_path = os.path.join(RAW_DIR, "deliveries.csv")
    batters_2025_path = os.path.join(EXTERNAL_DIR, "IPL2025Batters.csv")
    bowlers_2025_path = os.path.join(EXTERNAL_DIR, "IPL2025Bowlers.csv")

    supplement_season = None
    for candidate in [batters_2025_path, bowlers_2025_path]:
        filename = os.path.basename(candidate)
        year_match = re.search(r"(20\d{2})", filename)
        if year_match:
            supplement_season = int(year_match.group(1))
            break

    if not os.path.exists(matches_path) or not os.path.exists(deliveries_path):
        print(f"❌ Required data files not found in {RAW_DIR}")
        print("   Expected matches.csv and deliveries.csv")
        return False

    print(f"📂 Loading {matches_path}...")
    matches_df = pd.read_csv(matches_path)
    print(f"   Found {len(matches_df)} matches")

    print(f"📂 Loading {deliveries_path}...")
    deliveries_df = pd.read_csv(deliveries_path)
    print(f"   Found {len(deliveries_df)} deliveries")

    matches_df.columns = [c.strip().lower() for c in matches_df.columns]
    deliveries_df.columns = [c.strip().lower() for c in deliveries_df.columns]
    matches_df["season_year"] = matches_df["season"].apply(parse_season)

    for col in ["team1", "team2", "winner", "toss_winner"]:
        if col in matches_df.columns:
            matches_df[col] = matches_df[col].map(canonical_team_name)
    for col in ["batting_team", "bowling_team"]:
        if col in deliveries_df.columns:
            deliveries_df[col] = deliveries_df[col].map(canonical_team_name)

    batters_2025 = pd.read_csv(batters_2025_path) if os.path.exists(batters_2025_path) else pd.DataFrame()
    bowlers_2025 = pd.read_csv(bowlers_2025_path) if os.path.exists(bowlers_2025_path) else pd.DataFrame()
    player_metadata = build_player_metadata()

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # Teams
        all_teams = set()
        for col in ["team1", "team2", "winner", "toss_winner"]:
            if col in matches_df.columns:
                all_teams.update(matches_df[col].dropna().unique())
        for df in [batters_2025, bowlers_2025]:
            if not df.empty and "Team" in df.columns:
                all_teams.update(canonical_team_name(v) for v in df["Team"].dropna().unique())

        team_objs = {}
        for canonical in sorted(t for t in all_teams if t):
            short_name, home_city = TEAM_META.get(canonical, ("".join(w[0] for w in canonical.split()[:3]).upper(), "India"))
            team = models.Team(
                name=canonical,
                short_name=short_name,
                home_city=home_city,
            )
            db.add(team)
            db.flush()
            team_objs[canonical] = team
        db.commit()
        print(f"  ✓ {len(team_objs)} teams loaded")

        # Venues
        venue_objs = {}
        venue_names = sorted(str(v).strip() for v in matches_df["venue"].dropna().unique())
        for venue_name in venue_names:
            city_rows = matches_df.loc[matches_df["venue"] == venue_name, "city"].dropna()
            city = city_rows.iloc[0] if not city_rows.empty else infer_city(venue_name)
            venue = models.Venue(
                name=venue_name,
                city=city,
            )
            db.add(venue)
            db.flush()
            venue_objs[venue_name] = venue
        db.commit()
        print(f"  ✓ {len(venue_objs)} venues loaded")

        # Players
        current_team_map = build_current_team_map(deliveries_df, matches_df, batters_2025, bowlers_2025)
        player_names = set(matches_df["player_of_match"].dropna().astype(str))
        for col in ["batter", "non_striker", "bowler", "player_dismissed", "fielder"]:
            if col in deliveries_df.columns:
                player_names.update(deliveries_df[col].dropna().astype(str))
        for df in [batters_2025, bowlers_2025]:
            if not df.empty and "Player Name" in df.columns:
                player_names.update(df["Player Name"].dropna().astype(str))

        player_objs = {}
        for name in sorted(n.strip() for n in player_names if str(n).strip()):
            metadata = player_metadata.get(name, {})
            current_team = current_team_map.get(name)
            player = models.Player(
                name=name,
                team_id=team_objs[current_team].id if current_team in team_objs else None,
                batting_style=metadata.get("batting_style"),
                bowling_style=metadata.get("bowling_style"),
            )
            db.add(player)
            db.flush()
            player_objs[name] = player
        db.commit()
        print(f"  ✓ {len(player_objs)} players loaded")

        # Matches
        match_id_map = {}
        match_count = 0
        for _, row in matches_df.iterrows():
            t1 = team_objs.get(row.get("team1"))
            t2 = team_objs.get(row.get("team2"))
            if not t1 or not t2:
                continue

            winner = team_objs.get(row.get("winner"))
            toss_winner = team_objs.get(row.get("toss_winner"))
            venue = venue_objs.get(row.get("venue"))
            result = str(row.get("result", "")).lower()
            win_type = result if result in {"runs", "wickets"} else None

            player_of_match_name = row.get("player_of_match")
            player_of_match = player_objs.get(str(player_of_match_name).strip()) if pd.notna(player_of_match_name) else None

            match = models.Match(
                season=row.get("season_year"),
                date=str(row.get("date", "")),
                team1_id=t1.id,
                team2_id=t2.id,
                venue_id=venue.id if venue else None,
                toss_winner_id=toss_winner.id if toss_winner else None,
                toss_decision=str(row.get("toss_decision", "")).lower() or None,
                winner_id=winner.id if winner else None,
                win_margin=safe_int(row.get("result_margin"), None),
                win_type=win_type,
                player_of_match_id=player_of_match.id if player_of_match else None,
                match_status="completed",
            )
            db.add(match)
            db.flush()
            match_id_map[int(row["id"])] = match.id
            match_count += 1
        db.commit()
        print(f"  ✓ {match_count} matches loaded")

        # Deliveries
        del_count = 0
        for start in range(0, len(deliveries_df), 5000):
            chunk = deliveries_df.iloc[start:start + 5000]
            for _, row in chunk.iterrows():
                csv_match_id = safe_int(row.get("match_id"), None)
                db_match_id = match_id_map.get(csv_match_id)
                if not db_match_id:
                    continue

                db.add(models.Delivery(
                    match_id=db_match_id,
                    inning=safe_int(row.get("inning"), 1),
                    over_number=safe_int(row.get("over"), 0),
                    ball_number=safe_int(row.get("ball"), 0),
                    batsman_id=player_objs.get(str(row.get("batter", "")).strip()).id if pd.notna(row.get("batter")) and str(row.get("batter")).strip() in player_objs else None,
                    bowler_id=player_objs.get(str(row.get("bowler", "")).strip()).id if pd.notna(row.get("bowler")) and str(row.get("bowler")).strip() in player_objs else None,
                    runs_batsman=safe_int(row.get("batsman_runs"), 0),
                    runs_extras=safe_int(row.get("extra_runs"), 0),
                    runs_total=safe_int(row.get("total_runs"), 0),
                    is_wicket=safe_int(row.get("is_wicket"), 0),
                    dismissal_kind=str(row.get("dismissal_kind")) if pd.notna(row.get("dismissal_kind")) else None,
                    fielder_id=player_objs.get(str(row.get("fielder", "")).strip()).id if pd.notna(row.get("fielder")) and str(row.get("fielder")).strip() in player_objs else None,
                ))
                del_count += 1
            db.commit()
            print(f"   {min(start + 5000, len(deliveries_df))}/{len(deliveries_df)} deliveries...", end="\r")
        print(f"\n  ✓ {del_count} deliveries loaded")

        # Player season stats from ball-by-ball history
        deliveries_with_season = deliveries_df.merge(
            matches_df[["id", "season_year"]],
            left_on="match_id",
            right_on="id",
            how="left",
        )
        deliveries_with_season = deliveries_with_season.dropna(subset=["season_year"])

        batting_df = deliveries_with_season.copy()
        batting_df["ball_faced"] = (batting_df["extras_type"].fillna("") != "wides").astype(int)
        batting_df["dismissed_self"] = (batting_df["player_dismissed"] == batting_df["batter"]).astype(int)

        innings_batting = (
            batting_df.groupby(["batter", "season_year", "batting_team", "match_id"])
            .agg(
                runs=("batsman_runs", "sum"),
                balls=("ball_faced", "sum"),
            )
            .reset_index()
        )
        innings_batting["fifty"] = ((innings_batting["runs"] >= 50) & (innings_batting["runs"] < 100)).astype(int)
        innings_batting["hundred"] = (innings_batting["runs"] >= 100).astype(int)

        batting_stats = (
            batting_df.groupby(["batter", "season_year", "batting_team"])
            .agg(
                matches=("match_id", "nunique"),
                runs=("batsman_runs", "sum"),
                balls_faced=("ball_faced", "sum"),
                dismissals=("dismissed_self", "sum"),
            )
            .reset_index()
        )
        batting_counts = (
            innings_batting.groupby(["batter", "season_year", "batting_team"])
            .agg(
                fifties=("fifty", "sum"),
                hundreds=("hundred", "sum"),
            )
            .reset_index()
        )
        batting_stats = batting_stats.merge(
            batting_counts,
            on=["batter", "season_year", "batting_team"],
            how="left",
        ).fillna({"fifties": 0, "hundreds": 0})

        bowling_df = deliveries_with_season.copy()
        bowling_df["legal_ball"] = ~bowling_df["extras_type"].fillna("").isin(["wides", "noballs"])
        bowling_df["bowler_wicket"] = (
            (bowling_df["is_wicket"] == 1)
            & ~bowling_df["dismissal_kind"].fillna("").str.lower().isin(NON_BOWLER_DISMISSALS)
        ).astype(int)

        bowling_stats = (
            bowling_df.groupby(["bowler", "season_year", "bowling_team"])
            .agg(
                wickets=("bowler_wicket", "sum"),
                matches_bowled=("match_id", "nunique"),
                balls_bowled=("legal_ball", "sum"),
                runs_conceded=("total_runs", "sum"),
            )
            .reset_index()
        )

        stats_rows = {}
        for _, row in batting_stats.iterrows():
            player_name = str(row["batter"]).strip()
            player = player_objs.get(player_name)
            team = team_objs.get(row["batting_team"])
            if not player or not team:
                continue
            key = (player.id, int(row["season_year"]), team.id)
            stats_rows[key] = models.PlayerSeasonStats(
                player_id=player.id,
                team_id=team.id,
                season=int(row["season_year"]),
                matches=safe_int(row["matches"]),
                runs=safe_int(row["runs"]),
                balls_faced=safe_int(row["balls_faced"]),
                avg=round(row["runs"] / row["dismissals"], 2) if safe_int(row["dismissals"]) > 0 else float(row["runs"]),
                strike_rate=round((row["runs"] / row["balls_faced"]) * 100, 2) if safe_int(row["balls_faced"]) > 0 else 0.0,
                wickets=0,
                economy=0.0,
                matches_bowled=0,
                hundreds=safe_int(row["hundreds"]),
                fifties=safe_int(row["fifties"]),
            )

        for _, row in bowling_stats.iterrows():
            player_name = str(row["bowler"]).strip()
            player = player_objs.get(player_name)
            team = team_objs.get(row["bowling_team"])
            if not player or not team:
                continue
            key = (player.id, int(row["season_year"]), team.id)
            existing = stats_rows.get(key)
            economy = round((row["runs_conceded"] / row["balls_bowled"]) * 6, 2) if safe_int(row["balls_bowled"]) > 0 else 0.0
            if existing is None:
                stats_rows[key] = models.PlayerSeasonStats(
                    player_id=player.id,
                    team_id=team.id,
                    season=int(row["season_year"]),
                    matches=0,
                    runs=0,
                    balls_faced=0,
                    avg=0.0,
                    strike_rate=0.0,
                    wickets=safe_int(row["wickets"]),
                    economy=economy,
                    matches_bowled=safe_int(row["matches_bowled"]),
                    hundreds=0,
                    fifties=0,
                )
            else:
                existing.wickets = safe_int(row["wickets"])
                existing.economy = economy
                existing.matches_bowled = safe_int(row["matches_bowled"])

        latest_supplement_season = supplement_season
        for _, row in batters_2025.iterrows():
            player = player_objs.get(str(row.get("Player Name", "")).strip())
            team = team_objs.get(canonical_team_name(row.get("Team")))
            if not player or not team or latest_supplement_season is None:
                continue
            key = (player.id, latest_supplement_season, team.id)
            stat = stats_rows.get(key) or models.PlayerSeasonStats(
                player_id=player.id,
                team_id=team.id,
                season=latest_supplement_season,
            )
            stat.matches = safe_int(row.get("Matches"))
            stat.runs = safe_int(row.get("Runs"))
            stat.balls_faced = safe_int(row.get("BF"))
            stat.avg = safe_float(row.get("AVG"))
            stat.strike_rate = safe_float(row.get("SR"))
            stat.hundreds = safe_int(row.get("100s"))
            stat.fifties = safe_int(row.get("50s"))
            stats_rows[key] = stat
            player.team_id = team.id

        for _, row in bowlers_2025.iterrows():
            player = player_objs.get(str(row.get("Player Name", "")).strip())
            team = team_objs.get(canonical_team_name(row.get("Team")))
            if not player or not team or latest_supplement_season is None:
                continue
            key = (player.id, latest_supplement_season, team.id)
            stat = stats_rows.get(key) or models.PlayerSeasonStats(
                player_id=player.id,
                team_id=team.id,
                season=latest_supplement_season,
            )
            stat.wickets = safe_int(row.get("WKT"))
            stat.economy = safe_float(row.get("ECO"))
            stat.matches_bowled = safe_int(row.get("MAT"))
            stats_rows[key] = stat
            player.team_id = team.id

        db.add_all(stats_rows.values())
        db.commit()
        print(f"  ✓ {len(stats_rows)} player-season rows loaded")

        print("\n✅ Production IPL data loaded successfully!")
        return True

    except Exception as e:
        print(f"❌ Error: {e}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    load_data()
