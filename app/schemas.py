"""
Pydantic v2 response schemas
"""
from pydantic import BaseModel
from typing import Optional, List


# ── Team ──────────────────────────────────────────────────────────────
class TeamBase(BaseModel):
    id: int
    name: str
    short_name: str
    home_city: Optional[str] = None
    primary_color: Optional[str] = "#1a73e8"
    secondary_color: Optional[str] = "#ffffff"

    model_config = {"from_attributes": True}


class TeamForm(BaseModel):
    team: TeamBase
    last5: List[str]          # e.g. ["W","L","W","W","L"]
    wins_last5: int
    avg_score_last5: float
    avg_conceded_last5: float


# ── Player ────────────────────────────────────────────────────────────
class PlayerBase(BaseModel):
    id: int
    name: str
    team_id: Optional[int] = None
    role: Optional[str] = None
    batting_style: Optional[str] = None
    bowling_style: Optional[str] = None

    model_config = {"from_attributes": True}


class PlayerStats(BaseModel):
    player: PlayerBase
    season: int
    matches: int
    runs: int
    avg: float
    strike_rate: float
    wickets: int
    economy: float


# ── Venue ─────────────────────────────────────────────────────────────
class VenueBase(BaseModel):
    id: int
    name: str
    city: Optional[str] = None
    avg_first_innings_score: float
    chasing_win_pct: float
    pace_wicket_pct: float
    spin_wicket_pct: float

    model_config = {"from_attributes": True}


# ── Match ─────────────────────────────────────────────────────────────
class MatchBase(BaseModel):
    id: int
    season: Optional[int] = None
    date: Optional[str] = None
    team1: Optional[TeamBase] = None
    team2: Optional[TeamBase] = None
    venue: Optional[VenueBase] = None
    winner: Optional[TeamBase] = None
    toss_winner: Optional[TeamBase] = None
    toss_decision: Optional[str] = None
    win_margin: Optional[int] = None
    win_type: Optional[str] = None
    match_status: str = "scheduled"

    model_config = {"from_attributes": True}


# ── Key Factor ────────────────────────────────────────────────────────
class KeyFactor(BaseModel):
    factor: str
    favors: str   # "team1" | "team2" | "neutral"
    impact: str   # "high" | "medium" | "low"


class PlayerToWatch(BaseModel):
    name: str
    team: str
    reason: str


class NewsImpactItem(BaseModel):
    headline: str
    affects_team: str
    category: str
    probability_change: float
    reason: str


# ── Pre-Match Prediction ──────────────────────────────────────────────
class PreMatchPrediction(BaseModel):
    match_id: Optional[int] = None
    team1: TeamBase
    team2: TeamBase
    venue: VenueBase
    team1_win_probability: float
    team2_win_probability: float
    confidence: str
    recommended_bat_first: str
    key_factors: List[KeyFactor]
    player_to_watch: List[PlayerToWatch]
    match_preview: str
    risk_factors: List[str]
    news_impact_summary: str
    news_impacts: List[NewsImpactItem] = []
    weather: Optional[dict] = None
    team1_form: Optional[TeamForm] = None
    team2_form: Optional[TeamForm] = None
    h2h: Optional[dict] = None


# ── Live Prediction ───────────────────────────────────────────────────
class LivePrediction(BaseModel):
    type: str = "prediction_update"
    match_id: str
    team1_win_prob: float
    team2_win_prob: float
    team1_name: str
    team2_name: str
    batting_team: str
    current_score: str
    overs: str
    current_batsmen: List[dict]
    current_bowler: dict
    required_runs: Optional[int] = None
    balls_remaining: Optional[int] = None
    crr: float
    rrr: Optional[float] = None
    ai_commentary: Optional[str] = None
    momentum: str = "neutral"
    probability_history: List[float] = []
    timestamp: str


# ── Matchup Prediction ────────────────────────────────────────────────
class MatchupPrediction(BaseModel):
    batsman: PlayerBase
    bowler: PlayerBase
    dismissal_probability: float
    expected_runs_per_ball: float
    advantage: str
    advantage_score: float
    bowler_likely_plan: str
    batsman_likely_response: str
    key_delivery_to_watch: str
    historical_pattern: str
    verdict: str
    confidence: str
    confidence_reason: str
    h2h_balls: int
    h2h_runs: int
    h2h_dismissals: int
