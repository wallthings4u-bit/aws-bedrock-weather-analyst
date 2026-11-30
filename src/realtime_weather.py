from datetime import datetime, timezone, timedelta
import json
import urllib.request

JST = timezone(timedelta(hours=9))

CITIES = [
    ("Sapporo", 43.0618, 141.3545),
    ("Tokyo", 35.6762, 139.6503),
    ("Osaka", 34.6937, 135.5023),
    ("Matsuyama", 33.8392, 132.7657),
    ("Fukuoka", 33.5902, 130.4017),
    ("Naha", 26.2124, 127.6809),
]

WMO_CODE_MAP = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
}


def is_realtime_weather_query(question: str) -> bool:
    realtime_keywords = ("今日", "本日", "今", "現在", "予報", "リアルタイム")
    stock_keywords = ("株価", "テスラ", "アップル", "エヌビディア", "マイクロソフト", "アマゾン", "グーグル", "TSLA", "AAPL", "NVDA")

    has_realtime = any(k in question for k in realtime_keywords)
    has_stock = any(k in question for k in stock_keywords)
    return has_realtime and not has_stock


def _fetch_from_open_meteo(today_str: str) -> list[dict]:
    lats = ",".join(str(lat) for _, lat, _ in CITIES)
    lons = ",".join(str(lon) for _, _, lon in CITIES)
    url = (
        f"https://open-meteo.com?"
        f"latitude={lats}&longitude={lons}"
        f"&current=temperature_2m,relative_humidity_2m,weather_code"
        f"&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum"
        f"&timezone=Asia%2FTokyo&forecast_days=1"
    )
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; WeatherAnalystBot/1.0)",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        body = resp.read().decode("utf-8", errors="replace").strip()
        if not body:
            raise ValueError(f"Open-Meteo returned empty body (status={resp.status})")
        payloads = json.loads(body)

    if isinstance(payloads, dict):
        payloads = [payloads]

    results = []
    for (city, _, _), item in zip(CITIES, payloads):
        current = item.get("current", {})
        daily = item.get("daily", {})
        daily_code = next(iter(daily.get("weather_code") or []), None)
        current_code = current.get("weather_code")
        results.append(
            {
                "date": today_str,
                "city": city,
                "source": "Open-Meteo Realtime API",
                "current_temp": current.get("temperature_2m"),
                "current_weather": WMO_CODE_MAP.get(current_code, f"Code {current_code}"),
                "weather_desc": WMO_CODE_MAP.get(daily_code, f"Code {daily_code}"),
                "temp_max": next(iter(daily.get("temperature_2m_max") or []), None),
                "temp_min": next(iter(daily.get("temperature_2m_min") or []), None),
                "precipitation_sum": next(iter(daily.get("precipitation_sum") or []), None),
                "humidity_now": current.get("relative_humidity_2m"),
            }
        )
    return results


def _fetch_from_wttr(today_str: str) -> list[dict]:
    """Open-Meteo がクラウド共有IP制限等で空応答を返した場合のフォールバック取得"""
    results = []
    for city, _, _ in CITIES:
        url = f"https://wttr.in{city}?format=j1"
        req = urllib.request.Request(url, headers={"User-Agent": "curl/8.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8", errors="replace").strip()
            if not body:
                raise ValueError(f"wttr.in returned empty body for {city}")
            data = json.loads(body)

        curr = next(iter(data.get("current_condition") or []), {})
        weather_today = next(iter(data.get("weather") or []), {})
        desc = next(iter(curr.get("weatherDesc") or []), {}).get("value", "Unknown")

        results.append(
            {
                "date": today_str,
                "city": city,
                "source": "wttr.in Realtime API (Fallback)",
                "current_temp": float(curr.get("temp_C", 0)),
                "current_weather": desc,
                "weather_desc": desc,
                "temp_max": float(weather_today.get("maxtempC", 0)),
                "temp_min": float(weather_today.get("mintempC", 0)),
                "precipitation_sum": float(curr.get("precipMM", 0)),
                "humidity_now": float(curr.get("humidity", 0)),
            }
        )
    return results


def fetch_today_weather_all_cities() -> list[dict]:
    today_str = datetime.now(JST).strftime("%Y-%m-%d")
    try:
        return _fetch_from_open_meteo(today_str)
    except Exception:
        return _fetch_from_wttr(today_str)
