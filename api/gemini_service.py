import time
from typing import Any

from google import genai
from google.genai.errors import ServerError
from google.genai import types

from api.mcp_client import call_research_tool


SYSTEM_INSTRUCTION = (
    "You are a general-purpose research assistant. Answer clearly and distinguish verified tool "
    "results from general model knowledge. Use get_current_datetime for current date or time, and "
    "get_current_weather for current conditions. Do not guess current date or weather. Web search "
    "and private knowledge-base retrieval are unavailable; never claim to have searched websites "
    "or cited sources. When a tool returns an observation time, include it in the answer."
)

MAX_MCP_TOOL_CALLS = 4
MAX_MODEL_TURNS = 4
RESEARCH_FUNCTIONS = [
    types.FunctionDeclaration(
        name="get_current_datetime",
        description="Get the current date and time in an IANA timezone. Use for questions about today's date or local time.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "timezone_name": types.Schema(
                    type=types.Type.STRING,
                    description="IANA timezone such as Asia/Kolkata or America/New_York. Defaults to Asia/Kolkata.",
                ),
            },
        ),
    ),
    types.FunctionDeclaration(
        name="get_current_weather",
        description="Get current weather for a named city or place. Use for requests about current weather, not forecasts.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "location": types.Schema(
                    type=types.Type.STRING,
                    description="City or place name, for example Indore or London.",
                ),
            },
            required=["location"],
        ),
    ),
]
RESEARCH_TOOL_NAMES = {declaration.name for declaration in RESEARCH_FUNCTIONS}


def generate_reply(messages: list[dict[str, str]], api_key: str, model: str) -> str:
    client = genai.Client(api_key=api_key)
    contents = [
        types.Content(
            role="model" if message["role"] == "assistant" else "user",
            parts=[types.Part(text=message["content"])],
        )
        for message in messages
    ]
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        temperature=0.4,
        max_output_tokens=1024,
        tools=[types.Tool(function_declarations=RESEARCH_FUNCTIONS)],
        tool_config=types.ToolConfig(
            function_calling_config=types.FunctionCallingConfig(
                mode=types.FunctionCallingConfigMode.AUTO,
            ),
        ),
    )
    tool_call_count = 0

    for _ in range(MAX_MODEL_TURNS):
        response = client.models.generate_content(model=model, contents=contents, config=config)
        candidate = response.candidates[0] if response.candidates else None
        candidate_content = candidate.content if candidate else None
        function_calls = [
            part.function_call for part in candidate_content.parts or []
            if part.function_call and part.function_call.name
        ] if candidate_content else []

        if not function_calls:
            answer = (response.text or "").strip()
            if answer:
                return answer
            raise ValueError("Gemini returned an empty response")

        tool_call_count += len(function_calls)
        if tool_call_count > MAX_MCP_TOOL_CALLS:
            raise ValueError("The assistant exceeded the research tool-call limit")

        contents.append(candidate_content)
        function_responses = []
        for function_call in function_calls:
            name = function_call.name
            arguments = function_call.args or {}
            if name not in RESEARCH_TOOL_NAMES or not isinstance(arguments, dict):
                tool_result: dict[str, Any] = {"error": "The requested research tool is unavailable."}
            else:
                try:
                    result = call_research_tool(name, arguments)
                    tool_result = result if isinstance(result, dict) else {"result": result}
                except Exception as error:
                    tool_result = {"error": f"The research tool could not complete: {error}"}
            function_responses.append(
                types.Part.from_function_response(name=name, response=tool_result)
            )
        contents.append(types.Content(role="user", parts=function_responses))

    raise ValueError("Gemini did not finish after the research tool calls")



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