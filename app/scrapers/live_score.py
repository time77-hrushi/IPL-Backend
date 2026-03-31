"""
Live score scraper — CricAPI primary, Cricbuzz fallback
"""
import os
import re
from urllib.parse import unquote
import httpx
from typing import Optional, Dict
from dotenv import load_dotenv

load_dotenv()

CRICAPI_KEY = os.getenv("CRICAPI_KEY", "")
CRICAPI_BASE = "https://api.cricapi.com/v1"


async def fetch_live_score_cricapi(match_id: str) -> Optional[Dict]:
    """Fetch live score from CricAPI."""
    if not CRICAPI_KEY or CRICAPI_KEY == "your_cricapi_key_here":
        return None
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{CRICAPI_BASE}/match_info",
                params={"apikey": CRICAPI_KEY, "id": match_id}
            )
            data = resp.json()
            if data.get("status") == "success":
                return _parse_cricapi_response(data.get("data", {}))
    except Exception as e:
        print(f"[CricAPI] Error: {e}")
    return None


def _parse_cricapi_response(data: dict) -> Dict:
    """Parse CricAPI response into standardised format."""
    score_data = data.get("score", [{}])
    current = score_data[0] if score_data else {}
    teams = data.get("teams", ["Team A", "Team B"])
    return {
        "team1": teams[0] if len(teams) > 0 else "Team A",
        "team2": teams[1] if len(teams) > 1 else "Team B",
        "batting_team": current.get("inning", "").replace(" Inning 1", "").replace(" Inning 2", ""),
        "score": current.get("r", 0),
        "wickets": current.get("w", 0),
        "overs": current.get("o", 0),
        "current_score_str": f"{current.get('r', 0)}/{current.get('w', 0)}",
        "status": data.get("status", ""),
        "match_started": data.get("matchStarted", False),
        "match_ended": data.get("matchEnded", False),
    }


async def fetch_live_score_cricbuzz(team1: str, team2: str) -> Optional[Dict]:
    """Fallback: Scrape Cricbuzz for live score."""
    try:
        # Use a more reliable public endpoint
        query = f"{team1.replace(' ', '+')}+vs+{team2.replace(' ', '+')}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        async with httpx.AsyncClient(timeout=10.0, headers=headers) as client:
            resp = await client.get(f"https://www.cricbuzz.com/cricket-match/live-scores")
            # Parse is simplified — real scraping needs more robust selectors
            if resp.status_code == 200:
                return _parse_cricbuzz_html(resp.text, team1, team2)
    except Exception as e:
        print(f"[Cricbuzz] Error: {e}")
    return None


def _parse_cricbuzz_html(html: str, team1: str, team2: str) -> Optional[Dict]:
    """Very basic HTML parser for Cricbuzz live scores."""
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "lxml")
        # Look for match cards
        match_cards = soup.find_all("div", class_="cb-mtch-lst")
        for card in match_cards:
            text = card.get_text()
            if team1.split()[0].lower() in text.lower() or team2.split()[0].lower() in text.lower():
                # Extract score pattern like "168/4 (18.2)"
                score_match = re.search(r"(\d+)/(\d+)\s*\(([0-9.]+)\)", text)
                if score_match:
                    runs = int(score_match.group(1))
                    wkts = int(score_match.group(2))
                    overs = float(score_match.group(3))
                    return {
                        "team1": team1,
                        "team2": team2,
                        "batting_team": team1,
                        "score": runs,
                        "wickets": wkts,
                        "overs": overs,
                        "current_score_str": f"{runs}/{wkts}",
                        "status": "live",
                        "match_started": True,
                        "match_ended": False,
                    }
    except Exception:
        pass
    return None


def generate_demo_live_state(match_id: str, over: float = 10.0) -> Dict:
    """Generate realistic demo live match state for development."""
    import random

    teams = {
        "MI-vs-CSK": ("Mumbai Indians", "Chennai Super Kings", 185),
        "RCB-vs-KKR": ("Royal Challengers Bengaluru", "Kolkata Knight Riders", 175),
        "DC-vs-PBKS": ("Delhi Capitals", "Punjab Kings", 168),
    }

    team1, team2, target = teams.get(match_id, (None, None, 180))
    if not team1 or not team2:
        decoded = unquote(match_id).replace("-", "_")
        if "_vs_" in decoded:
            left, right = decoded.split("_vs_", 1)
            team1 = left.replace("_", " ").strip() or "Team 1"
            team2 = right.replace("_", " ").strip() or "Team 2"
        else:
            team1, team2 = "Team 1", "Team 2"

    # Simulate 2nd innings
    balls_done = int(over * 6)
    expected_runs = int(target * (balls_done / 120) * random.uniform(0.85, 1.15))
    wickets = min(9, max(0, int(balls_done / 20) + random.randint(-1, 1)))

    runs_req = max(0, target - expected_runs)
    balls_rem = 120 - balls_done
    crr = round(expected_runs / max(over, 0.1), 2)
    rrr = round(runs_req / max(balls_rem / 6, 0.1), 2) if balls_rem > 0 else 99.9

    return {
        "team1": team1,
        "team2": team2,
        "batting_team": team2,
        "score": expected_runs,
        "wickets": wickets,
        "overs": over,
        "current_score_str": f"{expected_runs}/{wickets}",
        "target": target,
        "runs_required": runs_req,
        "balls_remaining": balls_rem,
        "crr": crr,
        "rrr": rrr,
        "status": "live",
        "match_started": True,
        "match_ended": runs_req <= 0 or wickets >= 10,
        "current_batsmen": [
            {"name": "Rohit Sharma", "runs": random.randint(30, 80), "balls": random.randint(25, 50)},
            {"name": "Hardik Pandya", "runs": random.randint(10, 35), "balls": random.randint(8, 25)},
        ],
        "current_bowler": {"name": "Jasprit Bumrah", "figures": f"4-0-{random.randint(25, 45)}-{random.randint(1, 3)}"},
        "last5_overs_runs": random.randint(35, 65),
        "last5_overs_wickets": random.randint(0, 3),
    }
