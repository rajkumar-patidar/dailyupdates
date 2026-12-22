from google import genai
from google.genai import types


SYSTEM_INSTRUCTION = (
    "You are Kisan Mitra, a helpful assistant for farmers and mandi users. "
    "Answer clearly and practically. Do not invent current prices, market data, "
    "or official rules. State when information may need verification. You are "
    "not a substitute for professional financial, legal, or agricultural advice."
)


def generate_reply(messages: list[dict[str, str]], api_key: str, model: str) -> str:
    client = genai.Client(api_key=api_key)
    contents = [
        types.Content(
            role="model" if message["role"] == "assistant" else "user",
            parts=[types.Part(text=message["content"])],
        )
        for message in messages
    ]
    response = client.models.generate_content(
        model=model,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.4,
            max_output_tokens=1024,
        ),
    )
    answer = (response.text or "").strip()
    if not answer:
        raise ValueError("Gemini returned an empty response")
    return answer