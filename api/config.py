import os
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
MANDI_MAX_CHART_AGE_DAYS = int(os.environ.get("MANDI_MAX_CHART_AGE_DAYS", "7"))
CHAT_RATE_LIMIT_STORAGE = os.environ.get("CHAT_RATE_LIMIT_STORAGE", "memory://")
MAX_CHAT_MESSAGES = 12
MAX_CHAT_MESSAGE_CHARS = 4000
MAX_CHAT_REQUEST_BYTES = 16 * 1024
CHAT_RATE_LIMIT = "10 per minute; 60 per hour"
CHAT_GLOBAL_DAILY_LIMIT = "100 per day"