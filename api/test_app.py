import json
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from google.genai.errors import ClientError

from api.app import app, build_mandi_rates, limiter, validate_mandi_rates


class ChatApiTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        app.config["RATELIMIT_ENABLED"] = False
        limiter.reset()
        self.client = app.test_client()

    def test_health_has_request_id_and_security_headers(self):
        with patch("api.app.GEMINI_API_KEY", "test-key"):
            response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["chatConfigured"])
        self.assertTrue(response.headers["X-Request-ID"])
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")

    def test_rate_validation_reports_the_crop_and_out_of_range_values(self):
        rate = {
            "id": 1,
            "commodity": "Soybean",
            "estimatedArrivalBags": 3570,
            "minPrice": 2841,
            "maxPrice": 2921,
            "modalPrice": 2400,
            "prevDayChangePct": 0,
            "gradeNote": "Mandi chart",
            "buyingBand": "N/A",
            "recommendation": "HOLD",
            "lastUpdated": "2026-12-10T16:00:00+05:30",
        }

        with self.assertRaisesRegex(ValueError, "Soybean has modalPrice=2400 outside minPrice=2841 and maxPrice=2921"):
            validate_mandi_rates([rate])

    def test_small_source_modal_range_mismatch_is_kept_and_annotated(self):
        chart_date = date(2026, 12, 10)
        chart = {
            "auctionDate": chart_date.isoformat(),
            "complete": True,
            "rates": [{
                "commodity": "मक्का (Maize)",
                "estimatedArrivalBags": 4503,
                "minPrice": 2841,
                "maxPrice": 2921,
                "modalPrice": 2800,
            }],
        }

        rates = build_mandi_rates(chart, [], chart_date)
        validate_mandi_rates(rates)

        self.assertEqual(rates[0]["modalPrice"], 2800)
        self.assertEqual(rates[0]["estimatedArrivalBags"], 4503)
        self.assertIn("modal outside source range", rates[0]["gradeNote"])

    def test_chart_filename_date_is_used_instead_of_ocr_date(self):
        chart_date = date(2026, 12, 10)
        chart = {
            "auctionDate": "2026-10-12",
            "complete": True,
            "rates": [{
                "commodity": "मक्का (Maize)",
                "estimatedArrivalBags": 481,
                "minPrice": 2500,
                "maxPrice": 2850,
                "modalPrice": 2675,
            }],
        }

        rates = build_mandi_rates(chart, [], chart_date)
        validate_mandi_rates(rates)

        self.assertEqual(rates[0]["lastUpdated"], "2026-12-10T16:00:00+05:30")

    def test_rate_validation_rejects_negative_arrival_counts(self):
        rate = {
            "id": 1,
            "commodity": "Soybean",
            "estimatedArrivalBags": -1,
            "minPrice": 4000,
            "maxPrice": 4500,
            "modalPrice": 4250,
            "prevDayChangePct": 0,
            "gradeNote": "Mandi chart",
            "buyingBand": "N/A",
            "recommendation": "HOLD",
            "lastUpdated": "2026-12-10T16:00:00+05:30",
        }

        with self.assertRaisesRegex(ValueError, "non-negative integer number of bags"):
            validate_mandi_rates([rate])

    def test_chat_rejects_invalid_message_roles(self):
        response = self.client.post("/api/chat", json={"messages": [{"role": "system", "content": "Hi"}]})

        self.assertEqual(response.status_code, 400)

    def test_chat_reports_missing_api_key_without_calling_provider(self):
        with patch("api.app.GEMINI_API_KEY", ""):
            response = self.client.post("/api/chat", json={"messages": [{"role": "user", "content": "Hello"}]})

        self.assertEqual(response.status_code, 503)

    def test_chat_returns_mocked_gemini_answer(self):
        messages = [{"role": "user", "content": "How do I check a mandi rate?"}]
        with patch("api.app.GEMINI_API_KEY", "test-key"), patch(
            "api.app.generate_reply", return_value="Check the official market listing."
        ) as generate:
            response = self.client.post("/api/chat", json={"messages": messages})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["answer"], "Check the official market listing.")
        generate.assert_called_once()

    def test_chat_returns_request_id_for_provider_errors(self):
        provider_error = ClientError(403, {"error": {"status": "PERMISSION_DENIED", "message": "denied"}})
        with patch("api.app.GEMINI_API_KEY", "test-key"), patch(
            "api.app.generate_reply", side_effect=provider_error
        ):
            response = self.client.post("/api/chat", json={"messages": [{"role": "user", "content": "Hello"}]})

        self.assertEqual(response.status_code, 502)
        self.assertTrue(response.json["requestId"])

    def test_mandi_refresh_updates_the_json_served_by_rates_api(self):
        chart_date = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
        rates = [{
            "id": 1,
            "commodity": "Soybean",
            "estimatedArrivalBags": 3570,
            "minPrice": 4000,
            "maxPrice": 4500,
            "modalPrice": 4250,
            "prevDayChangePct": 0,
            "gradeNote": "Medium",
            "buyingBand": "4000-4400",
            "recommendation": "WATCH",
            "lastUpdated": f"{chart_date.isoformat()}T16:00:00+05:30",
        }]
        chart = {
            "auctionDate": chart_date.isoformat(),
            "complete": True,
            "rates": [{"commodity": "Soybean", "estimatedArrivalBags": 3570, "minPrice": 4000, "maxPrice": 4500, "modalPrice": 4250}],
        }
        with tempfile.TemporaryDirectory() as directory:
            data_file = Path(directory) / "mandi-rates.json"
            data_file.write_text(json.dumps(rates), encoding="utf-8")
            with patch("api.app.DATA_FILE", data_file), patch(
                "api.app.GEMINI_API_KEY", "test-key"
            ), patch("api.app.fetch_neemuch_chart", return_value=(b"chart", chart_date)) as fetch_chart, patch(
                "api.app.extract_mandi_chart", return_value=json.dumps(chart)
            ) as extract_chart:
                refresh = self.client.get("/api/refresh-mandi")
                served_rates = self.client.get("/api/mandi-rates")

        self.assertEqual(refresh.status_code, 200)
        self.assertEqual(refresh.json["count"], 1)
        self.assertEqual(served_rates.json, rates)
        self.assertEqual(served_rates.json[0]["estimatedArrivalBags"], 3570)
        fetch_chart.assert_called_once()
        extract_chart.assert_called_once()

    def test_mandsaur_rates_and_refresh_use_separate_file(self):
        chart_date = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
        chart = {
            "auctionDate": chart_date.isoformat(),
            "complete": True,
            "rates": [{
                "commodity": "मक्का (Maize)",
                "estimatedArrivalBags": 481,
                "minPrice": 2500,
                "maxPrice": 2850,
                "modalPrice": 2675,
            }],
        }
        with tempfile.TemporaryDirectory() as directory:
            neemuch_file = Path(directory) / "mandi-rates.json"
            mandsaur_file = Path(directory) / "mandsaur-mandi-rates.json"
            neemuch_file.write_text('[{"commodity":"Neemuch record"}]', encoding="utf-8")
            mandsaur_file.write_text("[]", encoding="utf-8")
            with patch("api.app.DATA_FILE", neemuch_file), patch(
                "api.app.MANDSAUR_DATA_FILE", mandsaur_file
            ), patch("api.app.GEMINI_API_KEY", "test-key"), patch(
                "api.app.MANDI_MAX_CHART_AGE_DAYS", 0
            ), patch("api.app.fetch_mandsaur_chart", return_value=(b"chart", chart_date)) as fetch_chart, patch(
                "api.app.extract_mandi_chart", return_value=json.dumps(chart)
            ) as extract_chart:
                refresh = self.client.get("/api/refresh-mandsaur")
                served_rates = self.client.get("/api/mandsaur-rates")
                neemuch_rates = self.client.get("/api/mandi-rates")

            persisted_mandsaur = json.loads(mandsaur_file.read_text(encoding="utf-8"))
            persisted_neemuch = json.loads(neemuch_file.read_text(encoding="utf-8"))

        self.assertEqual(refresh.status_code, 200)
        self.assertEqual(served_rates.json, persisted_mandsaur)
        self.assertEqual(served_rates.json[0]["estimatedArrivalBags"], 481)
        self.assertEqual(persisted_neemuch, [{"commodity": "Neemuch record"}])
        self.assertEqual(neemuch_rates.json, persisted_neemuch)
        self.assertEqual(extract_chart.call_args.args[-1], "Mandsaur")
        fetch_chart.assert_called_once()

    def test_invalid_mandi_refresh_preserves_existing_file(self):
        chart_date = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
        existing_rates = [{"previous": "data"}]
        with tempfile.TemporaryDirectory() as directory:
            data_file = Path(directory) / "mandi-rates.json"
            data_file.write_text(json.dumps(existing_rates), encoding="utf-8")
            with patch("api.app.DATA_FILE", data_file), patch(
                "api.app.GEMINI_API_KEY", "test-key"
            ), patch("api.app.fetch_neemuch_chart", return_value=(b"chart", chart_date)), patch(
                "api.app.extract_mandi_chart", return_value=json.dumps({"auctionDate": chart_date.isoformat(), "complete": True, "rates": []})
            ):
                response = self.client.get("/api/refresh-mandi")

            persisted_rates = json.loads(data_file.read_text(encoding="utf-8"))

        self.assertEqual(response.status_code, 502)
        self.assertEqual(persisted_rates, existing_rates)

    def test_stale_chart_is_rejected_without_replacing_existing_file(self):
        existing_rates = [{"previous": "data"}]
        with tempfile.TemporaryDirectory() as directory:
            data_file = Path(directory) / "mandi-rates.json"
            data_file.write_text(json.dumps(existing_rates), encoding="utf-8")
            with patch("api.app.DATA_FILE", data_file), patch(
                "api.app.GEMINI_API_KEY", "test-key"
            ), patch("api.app.MANDI_MAX_CHART_AGE_DAYS", 7), patch(
                "api.app.fetch_neemuch_chart",
                return_value=(b"chart", date.today() - timedelta(days=30)),
            ), patch(
                "api.app.extract_mandi_chart"
            ) as extract_chart:
                response = self.client.get("/api/refresh-mandi")

            persisted_rates = json.loads(data_file.read_text(encoding="utf-8"))

        self.assertEqual(response.status_code, 502)
        self.assertEqual(persisted_rates, existing_rates)
        extract_chart.assert_not_called()

    def test_old_chart_can_be_refreshed_when_age_limit_is_disabled(self):
        chart_date = datetime.now(timezone(timedelta(hours=5, minutes=30))).date() - timedelta(days=14)
        chart = {
            "auctionDate": chart_date.isoformat(),
            "complete": True,
            "rates": [{"commodity": "Soybean", "estimatedArrivalBags": 3570, "minPrice": 4000, "maxPrice": 4500, "modalPrice": 4250}],
        }
        with tempfile.TemporaryDirectory() as directory:
            data_file = Path(directory) / "mandi-rates.json"
            with patch("api.app.DATA_FILE", data_file), patch(
                "api.app.GEMINI_API_KEY", "test-key"
            ), patch("api.app.MANDI_MAX_CHART_AGE_DAYS", 0), patch(
                "api.app.fetch_neemuch_chart", return_value=(b"chart", chart_date)
            ), patch("api.app.extract_mandi_chart", return_value=json.dumps(chart)):
                response = self.client.get("/api/refresh-mandi")

            persisted_rates = json.loads(data_file.read_text(encoding="utf-8"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "updated")
        self.assertEqual(persisted_rates[0]["lastUpdated"], f"{chart_date.isoformat()}T16:00:00+05:30")


if __name__ == "__main__":
    unittest.main()