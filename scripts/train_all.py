"""
Train all ML models. Run after load_data.py and calculate_stats.py.
Usage: python3 scripts/train_all.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import init_db, SessionLocal
from app.ml.train_models import train_prematch_model, train_live_model, train_matchup_model

if __name__ == "__main__":
    init_db()
    db = SessionLocal()
    try:
        model_dir = os.getenv("MODEL_DIR", "./models/")
        os.makedirs(model_dir, exist_ok=True)

        print("=" * 55)
        print("  PitchIQ — ML Model Training")
        print("=" * 55)

        print("\n[1/3] Training Pre-Match Win Predictor...")
        train_prematch_model(db)

        print("\n[2/3] Training Live Win Probability Model...")
        train_live_model(db)

        print("\n[3/3] Training Batsman vs Bowler Matchup Model...")
        train_matchup_model(db)

        print("\n" + "=" * 55)
        print("  ✅ All 3 models trained and saved to ./models/")
        print("=" * 55)
    finally:
        db.close()
