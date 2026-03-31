"""
News fetcher — Google News RSS (free) + NewsAPI fallback
"""
import os
import xml.etree.ElementTree as ET
from datetime import datetime
import httpx
from typing import List, Dict
from dotenv import load_dotenv

load_dotenv()

NEWSAPI_KEY = os.getenv("NEWSAPI_KEY", "")


async def fetch_google_news_rss(query: str) -> List[Dict]:
    """Fetch from Google News RSS — completely free, no API key."""
    encoded = query.replace(" ", "+")
    url = f"https://news.google.com/rss/search?q={encoded}+cricket+IPL&hl=en-IN&gl=IN&ceid=IN:en"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code != 200:
                return []
            root = ET.fromstring(resp.text)
            items = []
            for item in root.findall(".//item")[:10]:
                title = item.findtext("title", "").strip()
                link = item.findtext("link", "").strip()
                pub_date = item.findtext("pubDate", "").strip()
                if title:
                    items.append({
                        "title": title,
                        "url": link,
                        "publishedAt": pub_date,
                        "source": "Google News"
                    })
            return items
    except Exception as e:
        print(f"[News RSS] Error: {e}")
        return []


async def fetch_newsapi(team_name: str) -> List[Dict]:
    """Fetch from NewsAPI.org — 100 free calls/day."""
    if not NEWSAPI_KEY or NEWSAPI_KEY == "your_newsapi_key_here":
        return []
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://newsapi.org/v2/everything",
                params={
                    "q": f"{team_name} IPL cricket",
                    "sortBy": "publishedAt",
                    "pageSize": 10,
                    "language": "en",
                    "apiKey": NEWSAPI_KEY,
                }
            )
            data = resp.json()
            articles = data.get("articles", [])
            return [
                {
                    "title": a["title"],
                    "url": a["url"],
                    "publishedAt": a["publishedAt"],
                    "source": a.get("source", {}).get("name", "NewsAPI")
                }
                for a in articles if a.get("title")
            ]
    except Exception as e:
        print(f"[NewsAPI] Error: {e}")
        return []


async def get_team_news(team_name: str) -> List[Dict]:
    """Get news for a team — try RSS first, then NewsAPI."""
    news = await fetch_google_news_rss(team_name)
    if not news and NEWSAPI_KEY:
        news = await fetch_newsapi(team_name)
    return news[:10]


def get_demo_news(team1: str, team2: str) -> List[Dict]:
    """Return realistic demo news items for development."""
    current_year = datetime.now().year
    return [
        {
            "title": f"{team1} captain confirms playing XI for tonight's match",
            "url": "#",
            "publishedAt": f"{current_year}-04-15T10:30:00Z",
            "source": "CricBuzz"
        },
        {
            "title": f"{team2} pacer doubtful with hamstring strain before crucial clash",
            "url": "#",
            "publishedAt": f"{current_year}-04-15T09:15:00Z",
            "source": "ESPNcricinfo"
        },
        {
            "title": f"Pitch report: {team1} home ground expected to be low and slow",
            "url": "#",
            "publishedAt": f"{current_year}-04-15T08:00:00Z",
            "source": "Times of India"
        },
        {
            "title": f"IPL {current_year}: {team1} lost 3 of last 4 matches — pressure mounts",
            "url": "#",
            "publishedAt": f"{current_year}-04-14T20:00:00Z",
            "source": "Hindustan Times"
        },
    ]
