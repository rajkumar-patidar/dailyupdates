import unittest
from types import SimpleNamespace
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

    def test_routes_requested_date_function_call_through_mcp_and_returns_model_answer(self):
        function_call = SimpleNamespace(
            name="get_current_datetime",
            args={"timezone_name": "Asia/Kolkata"},
        )
        model_tool_turn = SimpleNamespace(
            role="model",
            parts=[SimpleNamespace(function_call=function_call)],
        )
        first_response = SimpleNamespace(
            candidates=[SimpleNamespace(content=model_tool_turn)],
            text=None,
        )
        final_response = SimpleNamespace(candidates=[], text="Today is 28 December 2026 in India.")
        tool_result = {
            "date": "2026-12-28",
            "time": "21:00:00",
            "timezone": "Asia/Kolkata",
            "utc_offset": "+0530",
        }

        with patch("api.gemini_service.genai.Client") as client_factory, patch(
            "api.gemini_service.call_research_tool", return_value=tool_result
        ) as call_tool:
            client = client_factory.return_value
            client.models.generate_content.side_effect = [first_response, final_response]

            answer = generate_reply(
                [{"role": "user", "content": "What is today's date in India?"}],
                "test-key",
                "gemini-3.5-flash-lite",
            )

        self.assertEqual(answer, "Today is 28 December 2026 in India.")
        call_tool.assert_called_once_with("get_current_datetime", {"timezone_name": "Asia/Kolkata"})
        self.assertEqual(client.models.generate_content.call_count, 2)
        follow_up = client.models.generate_content.call_args_list[1].kwargs["contents"][-1]
        self.assertEqual(follow_up.role, "user")
        self.assertEqual(
            follow_up.parts[0].function_response.response,
            tool_result,
        )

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