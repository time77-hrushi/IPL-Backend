"""
Cricket statistics utility functions
"""
from sqlalchemy.orm import Session
from app import models
from typing import List, Tuple, Dict, Optional
import json


def get_team_form(db: Session, team_id: int, n: int = 5) -> Dict:
    """Return last N match results for a team."""
    matches = (
        db.query(models.Match)
        .filter(
            ((models.Match.team1_id == team_id) | (models.Match.team2_id == team_id)),
            models.Match.match_status == "completed"
        )
        .order_by(models.Match.date.desc())
        .limit(n)
        .all()
    )

    results = []
    scores = []
    conceded = []

    for m in matches:
        won = m.winner_id == team_id
        results.append("W" if won else "L")
        # Approximate scores from win margin
        if m.win_type == "runs":
            if won:
                scores.append(160 + (m.win_margin or 0))
                conceded.append(160)
            else:
                scores.append(160)
                conceded.append(160 + (m.win_margin or 0))
        else:
            scores.append(165)
            conceded.append(165)

    return {
        "last5": results,
        "wins_last5": results.count("W"),
        "avg_score_last5": sum(scores) / len(scores) if scores else 160.0,
        "avg_conceded_last5": sum(conceded) / len(conceded) if conceded else 160.0,
    }


def get_head_to_head(db: Session, team1_id: int, team2_id: int, venue_id: Optional[int] = None) -> Dict:
    """Return head-to-head stats between two teams."""
    query = db.query(models.Match).filter(
        ((models.Match.team1_id == team1_id) & (models.Match.team2_id == team2_id)) |
        ((models.Match.team1_id == team2_id) & (models.Match.team2_id == team1_id)),
        models.Match.match_status == "completed"
    )

    all_matches = query.all()
    venue_matches = [m for m in all_matches if venue_id and m.venue_id == venue_id]

    def count_wins(match_list, tid):
        return sum(1 for m in match_list if m.winner_id == tid)

    total = len(all_matches)
    t1_wins = count_wins(all_matches, team1_id)
    t2_wins = count_wins(all_matches, team2_id)

    v_total = len(venue_matches)
    v_t1_wins = count_wins(venue_matches, team1_id)

    return {
        "total_matches": total,
        "team1_wins": t1_wins,
        "team2_wins": t2_wins,
        "team1_win_pct": (t1_wins / total * 100) if total > 0 else 50.0,
        "venue_total": v_total,
        "venue_team1_wins": v_t1_wins,
        "venue_team2_wins": v_total - v_t1_wins,
        "venue_team1_win_pct": (v_t1_wins / v_total * 100) if v_total > 0 else 50.0,
    }


def get_player_stats(db: Session, player_id: int, season: Optional[int] = None) -> Optional[models.PlayerSeasonStats]:
    """Get latest season stats for a player."""
    query = db.query(models.PlayerSeasonStats).filter(
        models.PlayerSeasonStats.player_id == player_id
    )
    if season:
        query = query.filter(models.PlayerSeasonStats.season == season)
    return query.order_by(models.PlayerSeasonStats.season.desc()).first()


def get_batsman_vs_bowler_stats(db: Session, batsman_id: int, bowler_id: int) -> Dict:
    """Get head-to-head delivery stats between batsman and bowler."""
    deliveries = db.query(models.Delivery).filter(
        models.Delivery.batsman_id == batsman_id,
        models.Delivery.bowler_id == bowler_id
    ).all()

    balls = len(deliveries)
    runs = sum(d.runs_batsman for d in deliveries)
    dismissals = sum(d.is_wicket for d in deliveries)

    return {
        "h2h_balls": balls,
        "h2h_runs": runs,
        "h2h_dismissals": dismissals,
        "h2h_dismissal_rate": dismissals / balls if balls > 0 else 0.07,
        "h2h_run_rate": runs / balls if balls > 0 else 1.3,
    }


def get_top_batsmen(db: Session, team_id: int, season: int = 2024, n: int = 3) -> List[Dict]:
    """Get top N batsmen for a team by average."""
    stats = (
        db.query(models.PlayerSeasonStats)
        .filter(
            models.PlayerSeasonStats.team_id == team_id,
            models.PlayerSeasonStats.season == season,
            models.PlayerSeasonStats.balls_faced > 50,
        )
        .order_by(models.PlayerSeasonStats.avg.desc())
        .limit(n)
        .all()
    )
    return [{"avg": s.avg, "sr": s.strike_rate} for s in stats]


def get_top_bowlers(db: Session, team_id: int, season: int = 2024, n: int = 3) -> List[Dict]:
    """Get top N bowlers for a team by economy."""
    stats = (
        db.query(models.PlayerSeasonStats)
        .filter(
            models.PlayerSeasonStats.team_id == team_id,
            models.PlayerSeasonStats.season == season,
            models.PlayerSeasonStats.matches_bowled > 3,
            models.PlayerSeasonStats.economy > 0,
        )
        .order_by(models.PlayerSeasonStats.economy.asc())
        .limit(n)
        .all()
    )
    return [{"economy": s.economy, "wickets": s.wickets} for s in stats]


def get_season_points(db: Session, team_id: int, season: int) -> int:
    """Calculate approximate points on table for a team in a season."""
    wins = db.query(models.Match).filter(
        models.Match.winner_id == team_id,
        models.Match.season == season,
        models.Match.match_status == "completed"
    ).count()
    return wins * 2
