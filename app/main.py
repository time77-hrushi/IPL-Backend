"""
PitchIQ — FastAPI main application
"""
import asyncio
import os
from contextlib import asynccontextmanager
from urllib.parse import unquote
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

from app.database import init_db
from app.websocket.manager import manager
from app.websocket.live_loop import live_prediction_loop
from app.routers import matches, predictions, players, news

# Active live loops tracker
_live_tasks: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: init DB and train models if needed."""
    init_db()

    # Auto-train models if .pkl files are missing
    model_dir = os.getenv("MODEL_DIR", "./models/")
    models_exist = all(
        os.path.exists(os.path.join(model_dir, f))
        for f in ["prematch_model.pkl", "live_model.pkl", "matchup_model.pkl"]
    )
    if not models_exist:
        print("[Startup] Models not found — training now from historical IPL data if available...")
        try:
            from app.ml.train_models import train_prematch_model, train_live_model, train_matchup_model
            from app.database import SessionLocal
            db = SessionLocal()
            try:
                os.makedirs(model_dir, exist_ok=True)
                train_prematch_model(db)
                train_live_model(db)
                train_matchup_model(db)
                print("[Startup] All models trained successfully!")
            finally:
                db.close()
        except Exception as e:
            print(f"[Startup] Model training failed: {e}")

    yield
    # Shutdown: cancel all live loops
    for task in _live_tasks.values():
        task.cancel()


app = FastAPI(
    title="PitchIQ API",
    description="IPL Cricket Match Prediction API — ML + Claude AI",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────
app.include_router(matches.router)
app.include_router(predictions.router)
app.include_router(players.router)
app.include_router(players.matchup_router)
app.include_router(news.router)


# ── Venue & Team endpoints ────────────────────────────────────────────
from fastapi import Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app import models as db_models


def parse_match_id(match_id: str) -> tuple[str, str]:
    """Parse a frontend match identifier into team names."""
    decoded = unquote(match_id).strip()
    normalized = decoded.replace("-", "_")

    if "_vs_" in normalized:
      team1_raw, team2_raw = normalized.split("_vs_", 1)
    elif " vs " in decoded.lower():
      lower = decoded.lower()
      idx = lower.find(" vs ")
      team1_raw, team2_raw = decoded[:idx], decoded[idx + 4:]
    else:
      return "Team 1", "Team 2"

    team1 = team1_raw.replace("_", " ").strip() or "Team 1"
    team2 = team2_raw.replace("_", " ").strip() or "Team 2"
    return team1, team2


@app.get("/api/teams", tags=["teams"])
def list_teams(db: Session = Depends(get_db)):
    return db.query(db_models.Team).all()


@app.get("/api/teams/{team_id}/form", tags=["teams"])
def team_form(team_id: int, db: Session = Depends(get_db)):
    from app.utils.cricket_stats import get_team_form
    team = db.query(db_models.Team).get(team_id)
    if not team:
        from fastapi import HTTPException
        raise HTTPException(404, "Team not found")
    form = get_team_form(db, team_id)
    return {"team": team, **form}


@app.get("/api/teams/{team_id}/stats", tags=["teams"])
def team_stats(team_id: int, db: Session = Depends(get_db)):
    players = db.query(db_models.Player).filter(
        db_models.Player.team_id == team_id
    ).all()
    return {"team_id": team_id, "players": players}


@app.get("/api/venues", tags=["venues"])
def list_venues(db: Session = Depends(get_db)):
    return db.query(db_models.Venue).all()


@app.get("/api/venues/{venue_id}/stats", tags=["venues"])
def venue_stats(venue_id: int, db: Session = Depends(get_db)):
    venue = db.query(db_models.Venue).get(venue_id)
    if not venue:
        from fastapi import HTTPException
        raise HTTPException(404, "Venue not found")
    match_count = db.query(db_models.Match).filter(
        db_models.Match.venue_id == venue_id
    ).count()
    return {"venue": venue, "total_matches": match_count}


# ── WebSocket endpoint ────────────────────────────────────────────────
@app.websocket("/ws/live/{match_id}")
async def websocket_live(websocket: WebSocket, match_id: str):
    """WebSocket endpoint for live match predictions."""
    await manager.connect(websocket, match_id)
    team1, team2 = parse_match_id(match_id)

    # Start live loop if not already running for this match
    if match_id not in _live_tasks or _live_tasks[match_id].done():
        task = asyncio.create_task(
            live_prediction_loop(match_id, team1, team2)
        )
        _live_tasks[match_id] = task

    try:
        while True:
            # Keep connection alive, ignore incoming messages
            await asyncio.wait_for(websocket.receive_text(), timeout=25.0)
    except asyncio.TimeoutError:
        # Send ping
        try:
            await websocket.send_json({"type": "ping", "match_id": match_id})
        except Exception:
            pass
    except WebSocketDisconnect:
        manager.disconnect(websocket, match_id)
    except Exception:
        manager.disconnect(websocket, match_id)


# ── Health check ──────────────────────────────────────────────────────
@app.get("/health", tags=["system"])
def health():
    return {
        "status": "ok",
        "service": "PitchIQ API",
        "version": "1.0.0",
        "docs": "/docs",
    }


@app.get("/", tags=["system"])
def root():
    return {
        "message": "🏏 PitchIQ API — See the match before it happens",
        "docs": "/docs",
        "health": "/health",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
