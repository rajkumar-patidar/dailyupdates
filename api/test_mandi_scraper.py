import unittest
from datetime import date
from unittest.mock import patch

from api.mandi_scraper import _dated_chart_candidates, fetch_market_chart, validate_chart_date


class MandiScraperTests(unittest.TestCase):
    def test_selects_latest_dated_chart_from_neemuch_article(self):
        html = """
        <img src="/wp-content/uploads/2026/12/IMG-20261210-WA0036-1235x1536.jpg">
        <img src="/wp-content/uploads/2025/07/Picsart_25-06-28.png">
        <img src="https://dailymandibhav.net/wp-content/uploads/2026/12/IMG-20261212-WA0011.jpg">
        <img src="https://dailymandibhav.net/wp-content/uploads/2026/12/Screenshot_2026-12-28-17-42-01-56_c37d74246d9c81aa0bb824b57eaf7062.jpg">
        <img src="https://dailymandibhav.net/mandsaur/IMG-20261220-WA0001.jpg">
        <img src="https://other.example/IMG-20261230-WA0001.jpg">
        """

        chart_date, image_url = _dated_chart_candidates(html, "https://dailymandibhav.net/neemuch-mandi-bhav/")

        self.assertEqual(chart_date, date(2026, 12, 28))
        self.assertEqual(
            image_url,
            "https://dailymandibhav.net/wp-content/uploads/2026/12/Screenshot_2026-12-28-17-42-01-56_c37d74246d9c81aa0bb824b57eaf7062.jpg",
        )

    def test_rejects_pages_without_a_dated_chart_image(self):
        with self.assertRaisesRegex(ValueError, "no dated mandi chart"):
            _dated_chart_candidates(
                '<img src="https://dailymandibhav.net/wp-content/uploads/2025/07/chart.png">',
                "https://dailymandibhav.net/neemuch-mandi-bhav/",
            )

    def test_rejects_stale_or_future_chart_dates(self):
        with self.assertRaisesRegex(ValueError, "stale"):
            validate_chart_date(date(2026, 12, 10), max_age_days=7, today=date(2026, 12, 24))
        with self.assertRaisesRegex(ValueError, "future"):
            validate_chart_date(date(2026, 12, 25), today=date(2026, 12, 24))

    def test_zero_age_limit_allows_old_chart_for_local_testing(self):
        validate_chart_date(date(2026, 12, 10), max_age_days=0, today=date(2026, 12, 24))

    def test_fetches_dated_chart_from_mandsaur_article(self):
        html = '<img src="/wp-content/uploads/2026/12/IMG-20261210-WA0040.jpg">'
        with patch("api.mandi_scraper._request_bytes", side_effect=[html.encode(), b"chart-image"]) as fetch:
            image, chart_date = fetch_market_chart("mandsaur")

        self.assertEqual(image, b"chart-image")
        self.assertEqual(chart_date, date(2026, 12, 10))
        self.assertEqual(
            fetch.call_args_list[0].args[0],
            "https://dailymandibhav.net/mandsaur-mandi-bhav/",
        )

    def test_rejects_unknown_market_source(self):
        with self.assertRaisesRegex(ValueError, "Unsupported mandi market"):
            fetch_market_chart("other")


if __name__ == "__main__":
    unittest.main()