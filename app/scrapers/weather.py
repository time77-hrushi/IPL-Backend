"""
Weather fetcher — OpenWeatherMap free tier
"""
import os
import httpx
from typing import Optional, Dict
from dotenv import load_dotenv

load_dotenv()

OPENWEATHER_KEY = os.getenv("OPENWEATHER_KEY", "")
OWM_BASE = "https://api.openweathermap.org/data/2.5/weather"


async def get_weather(city: str) -> Dict:
    """Fetch current weather for a city."""
    if not OPENWEATHER_KEY or OPENWEATHER_KEY == "your_openweather_key_here":
        return _demo_weather(city)
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                OWM_BASE,
                params={
                    "q": f"{city},IN",
                    "appid": OPENWEATHER_KEY,
                    "units": "metric",
                }
            )
            data = resp.json()
            if data.get("cod") == 200:
                return {
                    "city": city,
                    "temp": round(data["main"]["temp"], 1),
                    "feels_like": round(data["main"]["feels_like"], 1),
                    "humidity": data["main"]["humidity"],
                    "wind_speed": round(data["wind"]["speed"] * 3.6, 1),  # m/s → km/h
                    "description": data["weather"][0]["description"].title(),
                    "icon": data["weather"][0]["icon"],
                    "condition": _weather_condition(data["weather"][0]["main"]),
                }
    except Exception as e:
        print(f"[Weather] Error: {e}")
    return _demo_weather(city)


def _weather_condition(main: str) -> str:
    """Convert OWM main weather to cricket impact."""
    mapping = {
        "Rain": "rain_risk",
        "Drizzle": "rain_risk",
        "Thunderstorm": "rain_risk",
        "Clear": "ideal",
        "Clouds": "overcast",
        "Haze": "hazy",
        "Mist": "hazy",
    }
    return mapping.get(main, "normal")


def _demo_weather(city: str) -> Dict:
    """Demo weather data for development."""
    city_weather = {
        "Mumbai": {"temp": 32.0, "humidity": 78, "wind_speed": 18.0, "description": "Partly Cloudy"},
        "Chennai": {"temp": 34.5, "humidity": 72, "wind_speed": 14.0, "description": "Hazy Sunshine"},
        "Bengaluru": {"temp": 28.0, "humidity": 65, "wind_speed": 12.0, "description": "Mostly Clear"},
        "Kolkata": {"temp": 35.0, "humidity": 80, "wind_speed": 10.0, "description": "Humid"},
        "Hyderabad": {"temp": 36.0, "humidity": 55, "wind_speed": 16.0, "description": "Hot & Clear"},
        "Delhi": {"temp": 38.0, "humidity": 40, "wind_speed": 22.0, "description": "Hot & Windy"},
        "Ahmedabad": {"temp": 39.0, "humidity": 35, "wind_speed": 20.0, "description": "Very Hot"},
        "Jaipur": {"temp": 37.0, "humidity": 38, "wind_speed": 18.0, "description": "Hot & Clear"},
    }
    w = city_weather.get(city, {"temp": 33.0, "humidity": 60, "wind_speed": 15.0, "description": "Clear"})
    return {
        "city": city,
        "temp": w["temp"],
        "feels_like": w["temp"] + 2,
        "humidity": w["humidity"],
        "wind_speed": w["wind_speed"],
        "description": w["description"],
        "icon": "01d",
        "condition": "ideal" if w["humidity"] < 70 else "overcast",
    }
