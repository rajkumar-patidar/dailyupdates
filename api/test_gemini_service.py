import unittest
from unittest.mock import patch

from google.genai.errors import ServerError

from api.gemini_service import extract_mandi_chart, generate_reply


class GeminiServiceTests(unittest.TestCase):
    def test_builds_sdk_request_and_returns_text(self):
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there"},
            {"role": "user", "content": "Explain modal price"},
        ]
        with patch("api.gemini_service.genai.Client") as client_factory:
            client = client_factory.return_value
            client.models.generate_content.return_value.text = "The most common traded price."

            result = generate_reply(messages, "test-key", "gemini-3.5-flash-lite")

        self.assertEqual(result, "The most common traded price.")
        client_factory.assert_called_once_with(api_key="test-key")
        request = client.models.generate_content.call_args.kwargs
        self.assertEqual(request["model"], "gemini-3.5-flash-lite")
        self.assertEqual([item.role for item in request["contents"]], ["user", "model", "user"])

    def test_mandi_extraction_sends_chart_image_without_search_grounding(self):
        with patch("api.gemini_service.genai.Client") as client_factory:
            client = client_factory.return_value
            client.models.generate_content.return_value.text = '{"auctionDate":"2026-12-24","complete":true,"rates":[]}'

            result = extract_mandi_chart(b"chart-image", "test-key", "gemini-3.5-flash-lite", ["Soybean"])

        self.assertIn('"complete":true', result)
        request = client.models.generate_content.call_args.kwargs
        self.assertEqual(request["model"], "gemini-3.5-flash-lite")
        self.assertIn("Soybean", request["contents"][0])
        self.assertIn("Transcribe printed values exactly", request["contents"][0])
        self.assertIn("do not empty the array", request["contents"][0])
        self.assertIn("estimatedArrivalBags", request["contents"][0])
        self.assertIn("अनुमानित आवक (बोरियों में)", request["contents"][0])
        self.assertEqual(request["contents"][1].inline_data.data, b"chart-image")
        self.assertEqual(request["contents"][1].inline_data.mime_type, "image/jpeg")
        config = request["config"]
        self.assertEqual(config.response_mime_type, "application/json")
        self.assertIsNone(config.tools)

    def test_mandi_extraction_retries_temporary_unavailable_error(self):
        unavailable = ServerError(503, {"error": {"status": "UNAVAILABLE"}})
        with patch("api.gemini_service.genai.Client") as client_factory, patch(
            "api.gemini_service.time.sleep"
        ) as sleep:
            client = client_factory.return_value
            client.models.generate_content.side_effect = [unavailable, type("Response", (), {"text": "{}"})()]

            result = extract_mandi_chart(b"chart-image", "test-key", "gemini-3.5-flash-lite", [])

        self.assertEqual(result, "{}")
        self.assertEqual(client.models.generate_content.call_count, 2)
        sleep.assert_called_once_with(1)


if __name__ == "__main__":
    unittest.main()