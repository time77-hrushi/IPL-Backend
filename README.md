# PitchIQ — IPL Cricket Match Prediction App

> **See the match before it happens** 🏏

A full-stack ML + AI web application that predicts IPL cricket match outcomes using machine learning ensemble models and Claude AI analysis.

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11 + FastAPI + SQLite + SQLAlchemy |
| ML | XGBoost + RandomForest + LogisticRegression (VotingClassifier) |
| AI | Anthropic Claude (claude-sonnet-4-5) |
| Frontend | React 18 + Vite + Tailwind CSS + Chart.js |
| Real-time | WebSocket (FastAPI native) |

## Quick Start

### 1. Setup Backend

```bash
cd pitchiq-backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip3 install -r requirements.txt
```

### 2. Configure API Keys (Optional)

Edit `.env` and add your free API keys:
- **Anthropic Claude** → [console.anthropic.com](https://console.anthropic.com)
- **CricAPI** → [cricapi.com](https://cricapi.com) (100 free calls/day)
- **NewsAPI** → [newsapi.org](https://newsapi.org) (100 free calls/day)
- **OpenWeatherMap** → [openweathermap.org](https://openweathermap.org/api) (1000 free calls/day)

> **Note**: The app works without API keys using demo data and heuristic predictions.

### 3. Seed Demo Data & Start Backend

```bash
# Seed the database with IPL teams, players, venues, matches
python3 scripts/seed_demo_data.py

# Train ML models (runs automatically on first startup too)
python3 scripts/train_all.py

# Start the API server
uvicorn app.main:app --reload --port 8000
```

API docs available at: http://localhost:8000/docs

### 4. Setup & Start Frontend

```bash
cd pitchiq-frontend
npm install
npm run dev
```

Open: http://localhost:5173

## Optional: Real Kaggle Data

1. Download from [Kaggle IPL Dataset](https://www.kaggle.com/datasets/patrickb1912/ipl-complete-dataset-20082020)
2. Place `matches.csv` and `deliveries.csv` in `data/raw/`
3. Run:
```bash
python3 scripts/load_data.py
python3 scripts/calculate_stats.py
python3 scripts/train_all.py
```

## Features

- **Pre-Match Prediction** — Win probability + Claude AI match preview + news impact
- **Live Match Dashboard** — Real-time probability via WebSocket, over-by-over chart
- **Batsman vs Bowler Matchup** — Dismissal probability + AI analysis
- **Team Form Dashboard** — Last 5 matches, current form indicators
- **News Impact Analysis** — Claude-powered news sentiment scoring

## API Endpoints

```
GET  /api/matches              List matches
GET  /api/predict/prematch     Pre-match win prediction
GET  /api/matchup              Batsman vs Bowler matchup
GET  /api/teams                All 10 IPL teams
GET  /api/venues               All venues with stats
GET  /api/news/{team_name}     Team news with AI analysis
WS   /ws/live/{match_id}       Live prediction WebSocket
```

## ML Model Accuracy Targets

| Stage | Features | Target Accuracy |
|---|---|---|
| Basic (team names only) | 2 | ~55% |
| + Venue + H2H | 8 | ~62% |
| + Player form | 14 | ~67% |
| + Toss + Weather | 18 | ~70% |
| + Claude news analysis | All | ~75% |
| + Live model (in-match) | 12 | ~78% |
