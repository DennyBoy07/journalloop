"""Auto context: free Open-Meteo weather (no key) + computed moon phase."""
import math
import urllib.request
import json as _json
from datetime import date

def moon_phase(when=None):
    """Moon phase name from the synodic cycle (known new moon 2000-01-06)."""
    when = when or date.today()
    synodic = 29.53058867
    known = date(2000, 1, 6)
    age = ((when - known).days % synodic)
    names = ["New Moon", "Waxing Crescent", "First Quarter", "Waxing Gibbous",
             "Full Moon", "Waning Gibbous", "Last Quarter", "Waning Crescent"]
    return names[int((age / synodic) * 8) % 8]

def fetch_weather(lat, lon):
    """Free Open-Meteo current weather, no key. Returns '' when offline."""
    try:
        url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
               "&current=temperature_2m,weather_code,relative_humidity_2m&timezone=auto")
        with urllib.request.urlopen(url, timeout=8) as r:
            cur = _json.load(r).get("current", {})
        codes = {0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
                 45: "Fog", 51: "Drizzle", 61: "Rain", 71: "Snow", 95: "Thunderstorm"}
        return f"{codes.get(cur.get('weather_code'), 'Unknown')}, {cur.get('temperature_2m', '?')}°C"
    except Exception:
        return ""
