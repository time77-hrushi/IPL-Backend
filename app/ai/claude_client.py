"""
Anthropic Claude API client — all 4 prompts
"""
import os
import json
import anthropic
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5")

_client = None


def get_client():
    global _client
    if _client is None and ANTHROPIC_API_KEY and ANTHROPIC_API_KEY != "your_claude_api_key_here":
        _client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    return _client


def _call_claude(system: str, user: str, max_tokens: int = 500) -> Optional[dict]:
    """Generic Claude call — returns parsed JSON or None."""
    client = get_client()
    if client is None:
        return None
    try:
        resp = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}]
        )
        raw = resp.content[0].text.strip()
        # Strip markdown code fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        return json.loads(raw)
    except Exception as e:
        print(f"[Claude] Error: {e}")
        return None


# ── PROMPT A: Pre-Match Full Prediction ───────────────────────────────

def get_prematch_analysis(
    team1: str, team2: str, venue: str, city: str, date: str,
    team1_form: str, team2_form: str,
    h2h_total: int, team1_h2h: int, team2_h2h: int,
    venue_team1_wins: int, venue_team2_wins: int,
    avg_first_innings: float, chasing_win_pct: float,
    pace_pct: float, spin_pct: float,
    team1_batsmen_stats: str, team1_bowlers_stats: str,
    team2_batsmen_stats: str, team2_bowlers_stats: str,
    temp: float, humidity: float, wind: float,
    news_headlines_list: str,
    ml_prob_team1: float, ml_prob_team2: float
) -> Optional[dict]:
    """PROMPT A — Pre-match full prediction."""
    system = (
        "You are PitchIQ, an expert IPL cricket prediction AI. "
        "Always respond with valid JSON only. No extra text. No markdown."
    )
    user = f"""Analyze this IPL match and predict outcome.

MATCH: {team1} vs {team2}
VENUE: {venue}, {city}
DATE: {date}

TEAM FORM — Last 5 matches:
{team1}: {team1_form}
{team2}: {team2_form}

HEAD TO HEAD (All IPL):
Total matches: {h2h_total}
{team1} wins: {team1_h2h}
{team2} wins: {team2_h2h}
At {venue}: {team1} {venue_team1_wins}W / {team2} {venue_team2_wins}W

VENUE STATS:
Average 1st innings score: {avg_first_innings}
Chasing win %: {chasing_win_pct}%
Pace wickets: {pace_pct}% | Spin wickets: {spin_pct}%

KEY PLAYERS:
{team1} Top batsmen: {team1_batsmen_stats}
{team1} Top bowlers: {team1_bowlers_stats}
{team2} Top batsmen: {team2_batsmen_stats}
{team2} Top bowlers: {team2_bowlers_stats}

WEATHER at {city}:
Temp: {temp}°C, Humidity: {humidity}%, Wind: {wind}km/h

LATEST NEWS (last 48 hours):
{news_headlines_list}

ML MODEL BASE PREDICTION:
{team1}: {ml_prob_team1}% | {team2}: {ml_prob_team2}%

Respond ONLY in this exact JSON:
{{
  "team1_win_probability": <number 0-100>,
  "team2_win_probability": <number 0-100>,
  "confidence": "<high|medium|low>",
  "recommended_bat_first": "<team1_name|team2_name>",
  "key_factors": [
    {{"factor": "string max 10 words", "favors": "<team1|team2>", "impact": "<high|medium|low>"}},
    {{"factor": "string", "favors": "...", "impact": "..."}},
    {{"factor": "string", "favors": "...", "impact": "..."}}
  ],
  "player_to_watch": [
    {{"name": "player name", "team": "team name", "reason": "max 15 words"}},
    {{"name": "player name", "team": "team name", "reason": "max 15 words"}}
  ],
  "match_preview": "3 sentences. Data-driven. Exciting.",
  "risk_factors": ["factor1 max 8 words", "factor2 max 8 words"],
  "news_impact_summary": "1 sentence on how news affects prediction"
}}"""
    return _call_claude(system, user, max_tokens=600)


# ── PROMPT B: Live Commentary ─────────────────────────────────────────

def get_live_commentary(
    team1: str, team2: str, batting_team: str,
    score: str, wickets: int, overs: str,
    crr: float, rrr: float, runs_needed: int, balls_left: int,
    batsman1: str, b1_runs: int, b1_balls: int,
    batsman2: str, b2_runs: int, b2_balls: int,
    bowler: str, bowler_figures: str,
    last3_overs: str,
    prev_team1_prob: float, new_team1_prob: float
) -> Optional[dict]:
    """PROMPT B — Live ball-by-ball commentary."""
    system = "You are PitchIQ live analyst. JSON only. Short, punchy, expert cricket analysis."
    user = f"""Live IPL match update. Give instant analysis.

{team1} vs {team2}
Batting: {batting_team}
Score: {score}/{wickets} in {overs} overs
Run rate: {crr} | Required: {rrr}
Runs needed: {runs_needed} off {balls_left} balls

Batsmen: {batsman1} {b1_runs}({b1_balls}) + {batsman2} {b2_runs}({b2_balls})
Current bowler: {bowler} — {bowler_figures}
Last 3 overs: {last3_overs} runs

Win probability just shifted: {prev_team1_prob}% → {new_team1_prob}% for {team1}

Respond ONLY in this JSON:
{{
  "commentary": "2 sentences. Specific. Exciting. Reference actual numbers.",
  "momentum": "<team1|team2|neutral>",
  "pressure_index": <number 1-10>,
  "key_battle_next": "batsman vs bowler or team tactic, max 10 words",
  "probability_shift_reason": "1 sentence why probability changed",
  "prediction_next_5_overs": "1 sentence what will likely happen"
}}"""
    return _call_claude(system, user, max_tokens=350)


# ── PROMPT C: Batsman vs Bowler Matchup ──────────────────────────────

def get_matchup_analysis(
    batsman_name: str, batsman_team: str, batting_style: str,
    career_avg: float, career_sr: float,
    vs_pace_avg: float, vs_spin_avg: float,
    recent_scores: str,
    bowler_name: str, bowler_team: str, bowling_style: str,
    economy: float, bowling_sr: float, total_wickets: int,
    vs_rhb: float, vs_lhb: float, recent_figures: str,
    h2h_balls: int, h2h_runs: int, h2h_dismissals: int,
    over_number: int, phase: str,
    current_score: str, wickets: int
) -> Optional[dict]:
    """PROMPT C — Batsman vs Bowler matchup analysis."""
    system = "You are PitchIQ matchup analyst. JSON only. Cricket expert analysis."
    user = f"""Analyze this IPL player matchup.

BATSMAN: {batsman_name}
Team: {batsman_team}
Batting: {batting_style}-hand
Career IPL: Avg {career_avg}, SR {career_sr}
vs Pace: avg {vs_pace_avg} | vs Spin: avg {vs_spin_avg}
Recent form (last 5 innings): {recent_scores}
vs {bowler_name} in IPL: {h2h_balls} balls, {h2h_runs} runs, {h2h_dismissals} dismissals

BOWLER: {bowler_name}
Team: {bowler_team}
Type: {bowling_style}
Career IPL: Economy {economy}, SR {bowling_sr}, {total_wickets} wickets
vs RHB economy: {vs_rhb} | vs LHB economy: {vs_lhb}
Recent form (last 3 matches): {recent_figures}

MATCH SITUATION:
Over: {over_number} ({phase}: powerplay/middle/death)
Score: {current_score}/{wickets}

Respond ONLY in this JSON:
{{
  "dismissal_probability": <number 0-100>,
  "expected_runs_per_ball": <float>,
  "advantage": "<batsman|bowler|neutral>",
  "advantage_score": <number -10 to +10, positive = batsman winning>,
  "bowler_likely_plan": "max 15 words. Specific delivery types.",
  "batsman_likely_response": "max 15 words. Specific shot areas.",
  "key_delivery_to_watch": "specific delivery type + line + length",
  "historical_pattern": "1 sentence on their past head-to-head battles",
  "verdict": "1 punchy sentence prediction",
  "confidence": "<high|medium|low>",
  "confidence_reason": "why high/medium/low, based on sample size"
}}"""
    return _call_claude(system, user, max_tokens=450)


# ── PROMPT D: News Impact Scorer ─────────────────────────────────────

def get_news_impact(
    team1: str, team2: str, venue: str,
    base_prob1: float, base_prob2: float,
    numbered_news_list: str
) -> Optional[dict]:
    """PROMPT D — News impact on match prediction."""
    system = "You are PitchIQ news analyst. Score news impact on match prediction. JSON only."
    user = f"""Score the impact of these news items on today's IPL match prediction.

MATCH: {team1} vs {team2} at {venue}
CURRENT PREDICTION: {team1} {base_prob1}% | {team2} {base_prob2}%

NEWS ITEMS (last 24 hours):
{numbered_news_list}

Respond ONLY in this JSON:
{{
  "news_impacts": [
    {{
      "headline": "shortened headline max 10 words",
      "affects_team": "<team1|team2|both>",
      "category": "<injury|fitness|selection|pitch|weather|form|other>",
      "probability_change": <number, e.g. -4.5 means reduce by 4.5%>,
      "reason": "max 10 words why"
    }}
  ],
  "final_team1_probability": <adjusted number 0-100>,
  "final_team2_probability": <adjusted number 0-100>,
  "biggest_factor": "most impactful news headline shortened",
  "overall_news_sentiment": "<positive_team1|positive_team2|neutral>"
}}"""
    return _call_claude(system, user, max_tokens=400)


# ── Fallback responses when Claude is unavailable ─────────────────────

def fallback_prematch(team1: str, team2: str, ml_prob1: float, ml_prob2: float) -> dict:
    return {
        "team1_win_probability": ml_prob1,
        "team2_win_probability": ml_prob2,
        "confidence": "medium",
        "recommended_bat_first": team1,
        "key_factors": [
            {"factor": "Team form advantage", "favors": "team1", "impact": "high"},
            {"factor": "Venue head-to-head record", "favors": "team2", "impact": "medium"},
            {"factor": "Toss and pitch conditions", "favors": "team1", "impact": "low"},
        ],
        "player_to_watch": [
            {"name": "Key batsman", "team": team1, "reason": "In excellent form this season"},
            {"name": "Key bowler", "team": team2, "reason": "Deadly in home conditions"},
        ],
        "match_preview": (
            f"This clash between {team1} and {team2} promises to be a thrilling contest. "
            f"With {team1} holding {ml_prob1:.0f}% win probability based on current form, "
            "both sides have everything to play for in this crucial IPL encounter."
        ),
        "risk_factors": ["Weather disruption possible", "Key player fitness concerns"],
        "news_impact_summary": "No major news-based adjustments to base prediction.",
    }


def fallback_live_commentary(team1: str, prob1: float, prob2: float) -> dict:
    return {
        "commentary": (
            f"The match is evenly poised with {team1} holding {prob1:.0f}% win probability. "
            "Both sides are fighting hard to gain the upper hand in this crucial phase."
        ),
        "momentum": "neutral",
        "pressure_index": 5,
        "key_battle_next": "Spinners vs middle-order batsmen in crucial phase",
        "probability_shift_reason": "Run rate pressure building as overs reduce",
        "prediction_next_5_overs": "Expect wickets to fall as pressure mounts",
    }
