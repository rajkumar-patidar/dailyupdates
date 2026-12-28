import unittest
from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from api.research_mcp import get_current_datetime, get_current_weather


class ResearchMcpToolTests(unittest.TestCase):
    def test_current_datetime_returns_date_and_offset_for_timezone(self):
        expected = datetime(2026, 12, 28, 12, 30, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
        with patch("api.research_mcp.datetime") as mocked_datetime:
            mocked_datetime.now.return_value = expected

            result = get_current_datetime("Asia/Kolkata")

        self.assertEqual(result, {
            "date": "2026-12-28",
            "time": "12:30:00",
            "timezone": "Asia/Kolkata",
            "utc_offset": "+0530",
        })

    def test_current_datetime_rejects_unknown_timezone(self):
        with self.assertRaisesRegex(ValueError, "Unknown IANA timezone"):
            get_current_datetime("Mars/Olympus")

    def test_weather_rejects_empty_location(self):
        with self.assertRaisesRegex(ValueError, "Enter a city"):
            get_current_weather("   ")

    def test_weather_reports_no_geocoding_match(self):
        with patch("api.research_mcp._fetch_json", return_value={"results": []}):
            with self.assertRaisesRegex(ValueError, "No location found"):
                get_current_weather("Unknown Place")

    def test_weather_resolves_location_and_returns_current_conditions(self):
        responses = [
            {"results": [{"name": "Auckland", "admin1": "Auckland", "country": "New Zealand", "latitude": -36.85, "longitude": 174.76}]},
            {
                "timezone": "Pacific/Auckland",
                "current": {
                    "time": "2026-12-28T10:00",
                    "temperature_2m": 21.5,
                    "relative_humidity_2m": 61,
                    "apparent_temperature": 22.1,
                    "precipitation": 0,
                    "weather_code": 2,
                    "wind_speed_10m": 13.4,
                },
                "current_units": {
                    "temperature_2m": "°C",
                    "relative_humidity_2m": "%",
                    "apparent_temperature": "°C",
                    "precipitation": "mm",
                    "wind_speed_10m": "km/h",
                },
            },
        ]
        with patch("api.research_mcp._fetch_json", side_effect=responses) as fetch_json:
            result = get_current_weather("Auckland")

        self.assertEqual(result["location"], "Auckland, Auckland, New Zealand")
        self.assertEqual(result["condition"], "Partly cloudy")
        self.assertEqual(result["temperature"], 21.5)
        self.assertEqual(result["timezone"], "Pacific/Auckland")
        self.assertEqual(fetch_json.call_count, 2)


if __name__ == "__main__":
    unittest.main()