from datetime import datetime, timezone, timedelta
import json
import urllib.request

JST = timezone(timedelta(hours=9))

# 気象データレイクと同じ主要6都市の緯度・経度
CITIES = {
    "Sapporo": (43.0618, 141.3545),
    "Tokyo": (35.6762, 139.6503),
    "Osaka": (34.6937, 135.5023),
    "Matsuyama": (33.8392, 132.7657),
    "Fukuoka": (33.5902, 130.4017),
    "Naha": (26.2124, 127.6809),
}

# WMO天気コードの英語表現（データレイクの weather_desc と統一）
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
    """
    質問が「今日・現在の天気（リアルタイムAPI対象）」かどうかを判定する。
    ※株価の質問が含まれる場合はデータレイク（Athena）側へ流す。
    """
    realtime_keywords = ("今日", "本日", "今", "現在", "予報", "リアルタイム")
    stock_keywords = ("株価", "テスラ", "アップル", "エヌビディア", "マイクロソフト", "アマゾン", "グーグル", "TSLA", "AAPL", "NVDA")

    has_realtime = any(k in question for k in realtime_keywords)
    has_stock = any(k in question for k in stock_keywords)
    return has_realtime and not has_stock


def fetch_today_weather_all_cities() -> list[dict]:
    """
    Open-Meteo Forecast API から主要6都市の本日の天気予報・現在気温をリアルタイム取得する。
    """
    today_str = datetime.now(JST).strftime("%Y-%m-%d")
    results = []

    for city, (lat, lon) in CITIES.items():
        url = (
            f"https://open-meteo.com?"
            f"latitude={lat}&longitude={lon}"
            f"&current=temperature_2m,relative_humidity_2m,weather_code"
            f"&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum"
            f"&timezone=Asia%2FTokyo&forecast_days=1"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "aws-bedrock-weather-analyst/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))

        current = payload.get("current", {})
        daily = payload.get("daily", {})

        daily_code = daily.get("weather_code", [None])[0]
        current_code = current.get("weather_code")

        results.append(
            {
                "date": today_str,
                "city": city,
                "source": "Open-Meteo Realtime API",
                "current_temp": current.get("temperature_2m"),
                "current_weather": WMO_CODE_MAP.get(current_code, f"Code {current_code}"),
                "weather_desc": WMO_CODE_MAP.get(daily_code, f"Code {daily_code}"),
                "temp_max": daily.get("temperature_2m_max", [None])[0],
                "temp_min": daily.get("temperature_2m_min", [None])[0],
                "precipitation_sum": daily.get("precipitation_sum", [None])[0],
                "humidity_now": current.get("relative_humidity_2m"),
            }
        )

    return results
