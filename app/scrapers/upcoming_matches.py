"""
Upcoming IPL 2026 fixtures scraper.

Parses the official IPL 2026 schedule cards from the public series page and
falls back to a checked-in cache when the live fetch is unavailable.
"""
import html
import json
import os
import re
from datetime import datetime

import httpx

IPL_2026_URL = "https://www.ipl.com/cricket/series-matches/ipl-2026/"
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CACHE_PATH = os.path.join(BASE_DIR, "data", "external", "ipl_2026_upcoming_cache.json")
PHASE_ONE_CACHE_PATH = os.path.join(BASE_DIR, "data", "external", "ipl_2026_phase1_cache.json")


def _to_iso_datetime(raw_value: str | None) -> str | None:
    if not raw_value:
        return None
    try:
        return datetime.strptime(raw_value, "%Y-%m-%d %H:%M:%S").isoformat()
    except Exception:
        return None


def _parse_schedule_cards(page_text: str) -> list[dict]:
    matches = []
    seen_ids = set()

    for raw_json in re.findall(r"data-info='(\{.*?\})'", page_text):
        try:
            payload = json.loads(html.unescape(raw_json))
        except Exception:
            continue

        if str(payload.get("ms_text", "")).strip().lower() != "upcoming":
            continue

        match_id = str(payload.get("match_id") or payload.get("id") or "").strip()
        if not match_id or match_id in seen_ids:
            continue
        seen_ids.add(match_id)

        matches.append({
            "id": payload.get("id"),
            "match_id": match_id,
            "team1": payload.get("t1") or payload.get("tm1_name"),
            "team2": payload.get("t2") or payload.get("tm2_name"),
            "venue": payload.get("venue"),
            "date": _to_iso_datetime(payload.get("date_time_gmt")),
            "date_time_gmt": payload.get("date_time_gmt"),
            "status": "upcoming",
            "display_time": payload.get("date_time_gmt_format"),
            "display_date": payload.get("date_time_fjy"),
            "source": "official_ipl_schedule",
            "url": payload.get("url"),
        })

    matches.sort(key=lambda item: item.get("date") or "")
    return matches


def _read_cache_file(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except Exception as exc:
        print(f"[Upcoming Fixtures] Cache read failed for {os.path.basename(path)}: {exc}")
        return []
    return payload.get("matches", []) if isinstance(payload, dict) else payload


def _load_cached_matches(limit: int | None = None) -> list[dict]:
    merged = []
    seen = set()
    for path in [PHASE_ONE_CACHE_PATH, CACHE_PATH]:
        for item in _read_cache_file(path):
            key = (
                item.get("date"),
                item.get("team1"),
                item.get("team2"),
            )
            if key in seen:
                continue
            seen.add(key)
            merged.append(item)
    merged = sorted(merged, key=lambda item: item.get("date") or "")
    return merged[:limit] if limit else merged


def _save_cache(matches: list[dict]) -> None:
    payload = {
        "source": IPL_2026_URL,
        "cached_at": datetime.utcnow().isoformat() + "Z",
        "matches": matches,
    }
    try:
        os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
        with open(CACHE_PATH, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
    except Exception as exc:
        print(f"[Upcoming Fixtures] Cache write failed: {exc}")


async def fetch_official_upcoming_matches(limit: int = 10) -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            response = await client.get(
                IPL_2026_URL,
                headers={"User-Agent": "Mozilla/5.0"},
            )
            response.raise_for_status()
        matches = _parse_schedule_cards(response.text)
        if matches:
            _save_cache(matches)
            return matches[:limit]
    except Exception as exc:
        print(f"[Upcoming Fixtures] Fetch failed: {exc}")

    cached_matches = _load_cached_matches(limit=limit)
    if cached_matches:
        return cached_matches
    return []
