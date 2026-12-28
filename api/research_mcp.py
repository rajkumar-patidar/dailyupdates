import json
from datetime import datetime
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from mcp.server.fastmcp import FastMCP


mcp = FastMCP("daily-update-research")
OPEN_METEO_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
WEATHER_DESCRIPTIONS = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def _fetch_json(url: str, params: dict[str, str]) -> dict[str, Any]:
    request = Request(
        f"{url}?{urlencode(params)}",
        headers={"User-Agent": "DailyUpdateResearchMCP/1.0", "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=10) as response:
            payload = json.loads(response.read())
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as error:
        raise RuntimeError("The weather service is temporarily unavailable.") from error

    if not isinstance(payload, dict):
        raise RuntimeError("The weather service returned an invalid response.")
    return payload


@mcp.tool()
def get_current_datetime(timezone_name: str = "Asia/Kolkata") -> dict[str, str]:
    """Return the current date and time for an IANA timezone, defaulting to India."""
    try:
        timezone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ValueError(f"Unknown IANA timezone: {timezone_name}") from error

    current = datetime.now(timezone)
    return {
        "date": current.date().isoformat(),
        "time": current.strftime("%H:%M:%S"),
        "timezone": timezone_name,
        "utc_offset": current.strftime("%z"),
    }


@mcp.tool()
def get_current_weather(location: str) -> dict[str, str | float | int]:
    """Return current weather for a city or place name using Open-Meteo."""
    search_term = location.strip()
    if not search_term:
        raise ValueError("Enter a city or place name.")
    if len(search_term) > 120:
        raise ValueError("Location must be 120 characters or fewer.")

    geocoding = _fetch_json(
        OPEN_METEO_GEOCODING_URL,
        {"name": search_term, "count": "1", "language": "en", "format": "json"},
    )
    results = geocoding.get("results")
    if not isinstance(results, list) or not results:
        raise ValueError(f"No location found for '{search_term}'.")

    place = results[0]
    if not isinstance(place, dict):
        raise RuntimeError("The location service returned an invalid result.")
    latitude = place.get("latitude")
    longitude = place.get("longitude")
    if type(latitude) not in (int, float) or type(longitude) not in (int, float):
        raise RuntimeError("The location service did not return valid coordinates.")

    forecast = _fetch_json(
        OPEN_METEO_FORECAST_URL,
        {
            "latitude": str(latitude),
            "longitude": str(longitude),
            "current": (
                "temperature_2m,relative_humidity_2m,apparent_temperature,"
                "precipitation,weather_code,wind_speed_10m"
            ),
            "timezone": "auto",
        },
    )
    current = forecast.get("current")
    units = forecast.get("current_units")
    if not isinstance(current, dict) or not isinstance(units, dict):
        raise RuntimeError("The weather service returned incomplete current conditions.")

    weather_code = current.get("weather_code")
    if type(weather_code) is not int:
        raise RuntimeError("The weather service returned an invalid weather code.")

    place_name = ", ".join(
        value for value in (place.get("name"), place.get("admin1"), place.get("country"))
        if isinstance(value, str) and value
    )
    return {
        "location": place_name or search_term,
        "observed_at": str(current.get("time", "")),
        "timezone": str(forecast.get("timezone", "")),
        "condition": WEATHER_DESCRIPTIONS.get(weather_code, f"Weather code {weather_code}"),
        "temperature": current.get("temperature_2m", "Unavailable"),
        "temperature_unit": str(units.get("temperature_2m", "°C")),
        "feels_like": current.get("apparent_temperature", "Unavailable"),
        "humidity": current.get("relative_humidity_2m", "Unavailable"),
        "humidity_unit": str(units.get("relative_humidity_2m", "%")),
        "precipitation": current.get("precipitation", "Unavailable"),
        "precipitation_unit": str(units.get("precipitation", "mm")),
        "wind_speed": current.get("wind_speed_10m", "Unavailable"),
        "wind_speed_unit": str(units.get("wind_speed_10m", "km/h")),
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")