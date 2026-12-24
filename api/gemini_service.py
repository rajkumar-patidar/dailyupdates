import time

from google import genai
from google.genai.errors import ServerError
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



def extract_mandi_chart(
    image_bytes: bytes,
    api_key: str,
    model: str,
    known_commodities: list[str],
    market_name: str = "Neemuch",
) -> str:
    client = genai.Client(api_key=api_key)
    commodity_names = ", ".join(known_commodities) if known_commodities else "none"
    prompt = (
        f"Transcribe the {market_name} mandi rate chart in the attached image. "
        "Return one JSON object with complete as a boolean, unreadableRows as an array of chart row numbers, and rates as an array. "
        "Each rates item must contain commodity, estimatedArrivalBags, minPrice, maxPrice, and modalPrice. "
        "Use the exact existing commodity label when the crop matches one of these labels: "
        f"{commodity_names}. Otherwise use the crop name shown in the chart, in Hindi with English in parentheses when clear. "
        "In each row, read the three rightmost price columns from left to right as minimum, maximum, then modal price; values are rupees per quintal. "
        "Never reorder these three values. Transcribe printed values exactly even if one appears inconsistent with another. "
        "Read estimatedArrivalBags only from the chart column headed अनुमानित आवक (बोरियों में); it is the number of bags for that crop. "
        "Do not confuse this with the neighboring estimated quintal column or the price columns. "
        "Return bag counts as integers; if a handwritten count has a trailing K mark, do not multiply the digits by 1,000. "
        "Ignore the total row, arrival quantities, advertisements, and all text outside the chart. "
        "Do not infer missing prices, add crops, or correct unclear digits. "
        "Include every commodity row that has an auction price. If all three price cells contain dashes or are blank, omit that no-auction row; it is not unreadable. "
        "Set complete=false only when a populated row or its bag count or required price cannot be read, and list its row number in unreadableRows. "
        "Still include every other legible row in rates; do not empty the array because one row is unclear."
    )
    request = {
        "model": model,
        "contents": [prompt, types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg")],
        "config": types.GenerateContentConfig(
            system_instruction=f"Transcribe only legible data from the provided {market_name} mandi chart image. Never use outside knowledge or estimate values.",
            temperature=0,
            max_output_tokens=8192,
            response_mime_type="application/json",
        ),
    }
    for attempt in range(3):
        try:
            response = client.models.generate_content(**request)
            break
        except ServerError as error:
            if error.code != 503 or attempt == 2:
                raise
            time.sleep(2 ** attempt)
    result = (response.text or "").strip()
    if not result:
        raise ValueError("Gemini returned an empty mandi chart transcription")
    return result