"""
Live match prediction loop — async background task
"""
import asyncio
import json
from datetime import datetime
from typing import Optional

from app.websocket.manager import manager
from app.scrapers.live_score import fetch_live_score_cricapi, generate_demo_live_state
from app.ml.predict import predict_live
from app.ml.features import build_live_features
from app.ai.claude_client import get_live_commentary, fallback_live_commentary

import os
SCRAPE_INTERVAL = int(os.getenv("SCRAPE_INTERVAL", "30"))
DEMO_MODE = os.getenv("CRICAPI_KEY", "your_cricapi_key_here") == "your_cricapi_key_here"


async def live_prediction_loop(match_id: str, team1: str, team2: str, target: int = 180):
    """
    Background asyncio task that:
    1. Polls live score every SCRAPE_INTERVAL seconds
    2. Runs ML prediction
    3. Every 2 overs: calls Claude for commentary
    4. Broadcasts to all connected WebSocket clients
    """
    print(f"[LiveLoop] Starting loop for match {match_id}")
    last_commentary_over = -1.0
    probability_history = []
    last_team1_prob = 50.0
    over_sim = 0.0  # For demo mode simulation

    while manager.has_clients(match_id):
        try:
            # ── Step 1: Get live score ────────────────────────────────
            if DEMO_MODE:
                over_sim = min(over_sim + 0.5, 19.9)
                live = generate_demo_live_state(match_id, over_sim)
            else:
                live = await fetch_live_score_cricapi(match_id)
                if not live:
                    live = generate_demo_live_state(match_id, over_sim)
                    over_sim = min(over_sim + 0.5, 19.9)

            # ── Step 2: Build feature vector ──────────────────────────
            overs = float(live.get("overs", 10.0))
            score = int(live.get("score", 80))
            wickets = int(live.get("wickets", 2))
            runs_req = int(live.get("runs_required", target - score))
            balls_rem = int(live.get("balls_remaining", max(0, (20 - overs) * 6)))
            crr = float(live.get("crr", score / max(overs, 0.1)))
            rrr = float(live.get("rrr", runs_req / max(balls_rem / 6, 0.1)))
            last5_runs = int(live.get("last5_overs_runs", 42))
            last5_wkts = int(live.get("last5_overs_wickets", 1))
            is_2nd = overs > 0 and runs_req > 0

            features = build_live_features(
                runs_scored=score,
                wickets_fallen=wickets,
                overs_completed=overs,
                runs_required=runs_req,
                balls_remaining=balls_rem,
                crr=crr,
                rrr=rrr if is_2nd else 0,
                last5_runs=last5_runs,
                last5_wickets=last5_wkts,
                batsmen_avg_remaining=22.0,
                venue_chasing_win_pct=50.0,
                is_second_innings=is_2nd,
            )

            # ── Step 3: Run ML prediction ─────────────────────────────
            batting_win_prob, fielding_win_prob = predict_live(features)

            # Map to team probabilities
            batting_team = live.get("batting_team", team2)
            if batting_team == team1:
                team1_prob = batting_win_prob
                team2_prob = fielding_win_prob
            else:
                team2_prob = batting_win_prob
                team1_prob = fielding_win_prob

            probability_history.append(team1_prob)
            if len(probability_history) > 40:
                probability_history = probability_history[-40:]

            # ── Step 4: Claude commentary every 2 overs ───────────────
            commentary = None
            if abs(overs - last_commentary_over) >= 2.0:
                batsmen = live.get("current_batsmen", [
                    {"name": "Batsman 1", "runs": 0, "balls": 0},
                    {"name": "Batsman 2", "runs": 0, "balls": 0},
                ])
                bowler = live.get("current_bowler", {"name": "Bowler", "figures": "0-0-0-0"})
                b1 = batsmen[0] if batsmen else {"name": "?", "runs": 0, "balls": 0}
                b2 = batsmen[1] if len(batsmen) > 1 else {"name": "?", "runs": 0, "balls": 0}

                result = await asyncio.to_thread(
                    get_live_commentary,
                    team1, team2,
                    batting_team,
                    str(score), wickets, str(round(overs, 1)),
                    crr, rrr if is_2nd else 0,
                    runs_req if is_2nd else 0, balls_rem,
                    b1["name"], b1["runs"], b1["balls"],
                    b2["name"], b2["runs"], b2["balls"],
                    bowler["name"], bowler.get("figures", "0-0-0-0"),
                    str(last5_runs),
                    last_team1_prob, team1_prob
                )

                if result is None:
                    result = fallback_live_commentary(team1, team1_prob, team2_prob)

                commentary = result.get("commentary", "")
                momentum = result.get("momentum", "neutral")
                last_commentary_over = overs
            else:
                # Keep existing commentary
                current_state = manager.match_states.get(match_id, {})
                commentary = current_state.get("ai_commentary", "")
                momentum = current_state.get("momentum", "neutral")

            last_team1_prob = team1_prob

            # ── Step 5: Broadcast ─────────────────────────────────────
            payload = {
                "type": "prediction_update",
                "match_id": match_id,
                "team1_win_prob": round(team1_prob, 1),
                "team2_win_prob": round(team2_prob, 1),
                "team1_name": team1,
                "team2_name": team2,
                "batting_team": batting_team,
                "current_score": live.get("current_score_str", f"{score}/{wickets}"),
                "overs": str(round(overs, 1)),
                "current_batsmen": live.get("current_batsmen", []),
                "current_bowler": live.get("current_bowler", {"name": "—", "figures": "—"}),
                "required_runs": runs_req if is_2nd else None,
                "balls_remaining": balls_rem if is_2nd else None,
                "target": target,
                "crr": round(crr, 2),
                "rrr": round(rrr, 2) if is_2nd else None,
                "ai_commentary": commentary,
                "momentum": momentum,
                "probability_history": probability_history[-20:],
                "timestamp": datetime.utcnow().isoformat(),
            }

            await manager.broadcast(match_id, payload)

            # Stop if match ended
            if live.get("match_ended", False):
                print(f"[LiveLoop] Match {match_id} ended.")
                break

        except Exception as e:
            print(f"[LiveLoop] Error in loop: {e}")

        # ── Ping every 25s, update every SCRAPE_INTERVAL ─────────────
        await asyncio.sleep(SCRAPE_INTERVAL)

    print(f"[LiveLoop] No clients left for {match_id}. Stopping loop.")
