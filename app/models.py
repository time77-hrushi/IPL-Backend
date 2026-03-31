"""
SQLAlchemy ORM models — all 8 tables
"""
from sqlalchemy import Column, Integer, String, Float, Text, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class Team(Base):
    __tablename__ = "teams"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    short_name = Column(String, nullable=False)
    home_city = Column(String)
    primary_color = Column(String, default="#1a73e8")
    secondary_color = Column(String, default="#ffffff")

    players = relationship("Player", back_populates="team")


class Player(Base):
    __tablename__ = "players"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    team_id = Column(Integer, ForeignKey("teams.id"))
    role = Column(String)          # batsman, bowler, allrounder, wicketkeeper
    batting_style = Column(String) # right, left
    bowling_style = Column(String) # pace, off-spin, leg-spin, medium

    team = relationship("Team", back_populates="players")
    season_stats = relationship("PlayerSeasonStats", back_populates="player")


class Venue(Base):
    __tablename__ = "venues"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    city = Column(String)
    avg_first_innings_score = Column(Float, default=160.0)
    chasing_win_pct = Column(Float, default=50.0)
    pace_wicket_pct = Column(Float, default=55.0)
    spin_wicket_pct = Column(Float, default=45.0)
    capacity = Column(Integer, default=50000)


class Match(Base):
    __tablename__ = "matches"

    id = Column(Integer, primary_key=True, index=True)
    season = Column(Integer)
    date = Column(String)
    team1_id = Column(Integer, ForeignKey("teams.id"))
    team2_id = Column(Integer, ForeignKey("teams.id"))
    venue_id = Column(Integer, ForeignKey("venues.id"))
    toss_winner_id = Column(Integer, ForeignKey("teams.id"), nullable=True)
    toss_decision = Column(String, nullable=True)  # bat or field
    winner_id = Column(Integer, ForeignKey("teams.id"), nullable=True)
    win_margin = Column(Integer, nullable=True)
    win_type = Column(String, nullable=True)         # runs or wickets
    player_of_match_id = Column(Integer, ForeignKey("players.id"), nullable=True)
    match_status = Column(String, default="scheduled") # scheduled, live, completed

    team1 = relationship("Team", foreign_keys=[team1_id])
    team2 = relationship("Team", foreign_keys=[team2_id])
    venue = relationship("Venue")
    winner = relationship("Team", foreign_keys=[winner_id])
    toss_winner = relationship("Team", foreign_keys=[toss_winner_id])


class Delivery(Base):
    __tablename__ = "deliveries"

    id = Column(Integer, primary_key=True, index=True)
    match_id = Column(Integer, ForeignKey("matches.id"), index=True)
    inning = Column(Integer)
    over_number = Column(Integer)
    ball_number = Column(Integer)
    batsman_id = Column(Integer, ForeignKey("players.id"), nullable=True)
    bowler_id = Column(Integer, ForeignKey("players.id"), nullable=True)
    runs_batsman = Column(Integer, default=0)
    runs_extras = Column(Integer, default=0)
    runs_total = Column(Integer, default=0)
    is_wicket = Column(Integer, default=0)
    dismissal_kind = Column(String, nullable=True)
    fielder_id = Column(Integer, ForeignKey("players.id"), nullable=True)


class PlayerSeasonStats(Base):
    __tablename__ = "player_season_stats"

    id = Column(Integer, primary_key=True, index=True)
    player_id = Column(Integer, ForeignKey("players.id"), index=True)
    team_id = Column(Integer, ForeignKey("teams.id"), nullable=True, index=True)
    season = Column(Integer)
    matches = Column(Integer, default=0)
    runs = Column(Integer, default=0)
    balls_faced = Column(Integer, default=0)
    avg = Column(Float, default=0.0)
    strike_rate = Column(Float, default=0.0)
    wickets = Column(Integer, default=0)
    economy = Column(Float, default=0.0)
    matches_bowled = Column(Integer, default=0)
    hundreds = Column(Integer, default=0)
    fifties = Column(Integer, default=0)

    player = relationship("Player", back_populates="season_stats")
    team = relationship("Team")


class PredictionLog(Base):
    __tablename__ = "predictions_log"

    id = Column(Integer, primary_key=True, index=True)
    match_id = Column(Integer, ForeignKey("matches.id"))
    predicted_at = Column(String)
    over_number = Column(Float, default=0.0)
    team1_win_prob = Column(Float)
    team2_win_prob = Column(Float)
    features_used = Column(Text)  # JSON string


class HeadToHead(Base):
    __tablename__ = "head_to_head"

    id = Column(Integer, primary_key=True, index=True)
    team1_id = Column(Integer, ForeignKey("teams.id"))
    team2_id = Column(Integer, ForeignKey("teams.id"))
    venue_id = Column(Integer, ForeignKey("venues.id"), nullable=True)
    total_matches = Column(Integer, default=0)
    team1_wins = Column(Integer, default=0)
    team2_wins = Column(Integer, default=0)
