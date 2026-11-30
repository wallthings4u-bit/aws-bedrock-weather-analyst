from datetime import datetime, timezone, timedelta
import json
import urllib.request

JST = timezone(timedelta(hours=9))

# 気象データレイクと同じ主要6都市の緯度・経度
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
    """質問が「今日・現在の天気（リアルタイムAPI対象）」かどうかを判定する。"""
    realtime_keywords = ("今日", "本日", "今", "現在", "予報", "リアルタイム")
    stock_keywords = ("株価", "テスラ", "アップル", "エヌビディア", "マイクロソフト", "アマゾン", "グーグル", "TSLA", "AAPL", "NVDA")

    has_realtime = any(k in question for k in realtime_keywords)
    has_stock = any(k in question for k in stock_keywords)
    return has_realtime and not has_stock


def fetch_today_weather_all_cities() -> list[dict]:
    """Open-Meteo Forecast API から主要6都市の本日の天気を1回のリクエストで一括取得する。"""
    today_str = datetime.now(JST).strftime("%Y-%m-%d")
    lats = ",".join(str(c[1]) for c in CITIES)
    lons = ",".join(str(c[2]) for c in CITIES)

    url = (
        f"https://open-meteo.com?"
        f"latitude={lats}&longitude={lons}"
        f"&current=temperature_2m,relative_humidity_2m,weather_code"
        f"&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum"
        f"&timezone=Asia%2FTokyo&forecast_days=1"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "aws-bedrock-weather-analyst/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        raw_text = resp.read().decode("utf-8").strip()
        if not raw_text:
            raise RuntimeError("Open-Meteo API から空のレスポンスが返されました。")
        payloads = json.loads(raw_text)

    if isinstance(payloads, dict):
        payloads = [payloads]

    results = []
    for (city, _, _), item in zip(CITIES, payloads):
        current = item.get("current", {})
        daily = item.get("daily", {})

        daily_codes = daily.get("weather_code") or [None]
        daily_code = daily_codes[0]
        current_code = current.get("weather_code")

        temp_max_list = daily.get("temperature_2m_max") or [None]
        temp_min_list = daily.get("temperature_2m_min") or [None]
        precip_list = daily.get("precipitation_sum") or [None]

        results.append(
            {
                "date": today_str,
                "city": city,
                "source": "Open-Meteo Realtime API",
                "current_temp": current.get("temperature_2m"),
                "current_weather": WMO_CODE_MAP.get(current_code, f"Code {current_code}"),
                "weather_desc": WMO_CODE_MAP.get(daily_code, f"Code {daily_code}"),
                "temp_max": temp_max_list[0],
                "temp_min": temp_min_list[0],
                "precipitation_sum": precip_list[0],
                "humidity_now": current.get("relative_humidity_2m"),
            }
        )

    return results
