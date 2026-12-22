import unittest
from unittest.mock import patch

from api.gemini_service import generate_reply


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


if __name__ == "__main__":
    unittest.main()