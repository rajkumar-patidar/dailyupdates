import unittest
from unittest.mock import patch

from google.genai.errors import ClientError

from api.app import app


class ChatApiTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_health_has_request_id_and_security_headers(self):
        with patch("api.app.GEMINI_API_KEY", "test-key"):
            response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["chatConfigured"])
        self.assertTrue(response.headers["X-Request-ID"])
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")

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


if __name__ == "__main__":
    unittest.main()