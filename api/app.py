import json
import math
import os
import tempfile
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, abort, g, jsonify, request, send_from_directory
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.middleware.proxy_fix import ProxyFix

from api.config import (
    CHAT_RATE_LIMIT,
    CHAT_GLOBAL_DAILY_LIMIT,
    CHAT_RATE_LIMIT_STORAGE,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    MANDI_MAX_CHART_AGE_DAYS,
    MAX_CHAT_MESSAGE_CHARS,
    MAX_CHAT_MESSAGES,
    MAX_CHAT_REQUEST_BYTES,
)
from api.gemini_service import extract_mandi_chart, generate_reply
from api.mandi_scraper import fetch_mandsaur_chart, fetch_neemuch_chart, validate_chart_date


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT_DIR / "public" / "assets" / "data" / "mandi-rates.json"
MANDSAUR_DATA_FILE = ROOT_DIR / "public" / "assets" / "data" / "mandsaur-mandi-rates.json"
FRONTEND_DIR = ROOT_DIR / "dist" / "daily-update" / "browser"
MANDI_TIMEZONE = timezone(timedelta(hours=5, minutes=30))
MANDI_REFRESH_LOCK = threading.Lock()
MAX_MODAL_RANGE_DEVIATION = 0.02

app = Flask(__name__, static_folder=None)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
app.config["MAX_CONTENT_LENGTH"] = MAX_CHAT_REQUEST_BYTES
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri=CHAT_RATE_LIMIT_STORAGE,
)


@app.before_request
def begin_request():
    g.request_id = uuid.uuid4().hex
    g.request_started = time.perf_counter()


@app.after_request
def finish_request(response):
    request_id = getattr(g, "request_id", "unknown")
    elapsed_ms = round((time.perf_counter() - getattr(g, "request_started", time.perf_counter())) * 1000)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    app.logger.info(
        "request_id=%s method=%s path=%s status=%s duration_ms=%s",
        request_id,
        request.method,
        request.path,
        response.status_code,
        elapsed_ms,
    )
    return response


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify({"error": "The request is too large. Shorten the message and try again."}), 413


@app.errorhandler(429)
def rate_limit_exceeded(_error):
    return jsonify({"error": "Request limit reached. Please try again later."}), 429


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "chatConfigured": bool(GEMINI_API_KEY)})


@app.get("/api/mandi-rates")
def mandi_rates():
    return read_mandi_rates(DATA_FILE, "Neemuch")


@app.get("/api/mandsaur-rates")
def mandsaur_rates():
    return read_mandi_rates(MANDSAUR_DATA_FILE, "Mandsaur")


def read_mandi_rates(data_file, market_name):
    try:
        with data_file.open(encoding="utf-8") as rates_file:
            rates = json.load(rates_file)
    except (OSError, json.JSONDecodeError):
        app.logger.exception("Unable to load %s mandi rates from %s", market_name, data_file)
        return jsonify({"error": "Mandi rates are temporarily unavailable."}), 500

    if not isinstance(rates, list):
        return jsonify({"error": "Mandi rates data must be a JSON array."}), 500

    return jsonify(rates)


def validate_mandi_rates(rates):
    if not isinstance(rates, list) or not rates:
        raise ValueError("Mandi rates must be a non-empty JSON array")

    required_fields = {
        "id", "commodity", "minPrice", "maxPrice", "modalPrice",
        "estimatedArrivalBags", "prevDayChangePct", "gradeNote", "buyingBand", "recommendation", "lastUpdated",
    }
    recommendations = {"STRONG BUY", "HOLD", "WATCH", "SELL"}
    identifiers = set()

    for rate in rates:
        if not isinstance(rate, dict) or not required_fields.issubset(rate):
            raise ValueError("Each rate must include all required fields")
        if type(rate["id"]) is not int or rate["id"] < 1 or rate["id"] in identifiers:
            raise ValueError("Rate IDs must be unique positive integers")
        identifiers.add(rate["id"])
        if not isinstance(rate["commodity"], str) or not rate["commodity"].strip():
            raise ValueError("Each rate must include a commodity name")
        if type(rate["estimatedArrivalBags"]) is not int or rate["estimatedArrivalBags"] < 0:
            raise ValueError("Estimated arrival must be a non-negative integer number of bags")
        for field in ("minPrice", "maxPrice", "modalPrice"):
            if type(rate[field]) not in (int, float) or not math.isfinite(rate[field]) or rate[field] <= 0:
                raise ValueError(f"{field} must be a positive number")
        if rate["minPrice"] > rate["maxPrice"]:
            raise ValueError(
                f"{rate['commodity']} has minPrice={rate['minPrice']} greater than "
                f"maxPrice={rate['maxPrice']}"
            )
        if rate["modalPrice"] < rate["minPrice"]:
            deviation = (rate["minPrice"] - rate["modalPrice"]) / rate["minPrice"]
        elif rate["modalPrice"] > rate["maxPrice"]:
            deviation = (rate["modalPrice"] - rate["maxPrice"]) / rate["maxPrice"]
        else:
            deviation = 0
        if deviation > MAX_MODAL_RANGE_DEVIATION:
            raise ValueError(
                f"{rate['commodity']} has modalPrice={rate['modalPrice']} outside "
                f"minPrice={rate['minPrice']} and maxPrice={rate['maxPrice']} "
                f"(deviation {deviation:.1%} exceeds {MAX_MODAL_RANGE_DEVIATION:.0%})"
            )
        change = rate["prevDayChangePct"]
        if type(change) not in (int, float) or not math.isfinite(change):
            raise ValueError("Daily change must be a finite number")
        if not all(isinstance(rate[field], str) for field in ("gradeNote", "buyingBand")):
            raise ValueError("Grade note and buying band must be strings")
        if rate["recommendation"] not in recommendations:
            raise ValueError("Recommendation is not supported")
        if not isinstance(rate["lastUpdated"], str):
            raise ValueError("lastUpdated must be an ISO 8601 timestamp")
        try:
            timestamp = datetime.fromisoformat(rate["lastUpdated"].replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError("lastUpdated must be an ISO 8601 timestamp") from error
        if timestamp.tzinfo is None:
            raise ValueError("lastUpdated must include a timezone")


def write_mandi_rates(rates, data_file=None):
    data_file = data_file or DATA_FILE
    data_file.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=data_file.parent,
            prefix=f".{data_file.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            json.dump(rates, temporary_file, ensure_ascii=False, indent=2)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, data_file)
    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


def get_current_mandi_rates(data_file=None):
    data_file = data_file or DATA_FILE
    try:
        with data_file.open(encoding="utf-8") as rates_file:
            rates = json.load(rates_file)
    except (OSError, json.JSONDecodeError):
        return None
    return rates if isinstance(rates, list) else None


def build_mandi_rates(chart, existing_rates, chart_date):
    if not isinstance(chart, dict):
        raise ValueError("Mandi chart transcription must be a JSON object")
    if chart.get("complete") is not True:
        unreadable_rows = chart.get("unreadableRows")
        detail = f"; unreadable chart rows: {unreadable_rows}" if unreadable_rows else ""
        raise ValueError(f"Mandi chart transcription is incomplete{detail}")
    if not isinstance(chart.get("rates"), list) or not chart["rates"]:
        raise ValueError("Mandi chart transcription has no rate rows")
    previous_by_name = {
        rate["commodity"].strip().casefold(): rate
        for rate in existing_rates or []
        if isinstance(rate, dict) and isinstance(rate.get("commodity"), str)
    }
    rates = []
    for row in chart["rates"]:
        if not isinstance(row, dict):
            raise ValueError("Each transcribed chart row must be an object")
        commodity = row.get("commodity")
        if not isinstance(commodity, str) or not commodity.strip():
            raise ValueError("Each transcribed chart row must have a commodity")

        modal_price = row.get("modalPrice")
        previous = previous_by_name.get(commodity.strip().casefold(), {})
        previous_modal = previous.get("modalPrice")
        previous_date = previous.get("lastUpdated")
        min_price = row.get("minPrice")
        max_price = row.get("maxPrice")
        change_pct = 0
        if type(previous_modal) in (int, float) and previous_modal > 0 and isinstance(previous_date, str):
            try:
                previous_day = datetime.fromisoformat(previous_date.replace("Z", "+00:00")).date()
                if previous_day < chart_date:
                    change_pct = round((modal_price - previous_modal) / previous_modal * 100, 2)
            except (TypeError, ValueError):
                pass

        grade_note = previous.get("gradeNote", "मंडी चार्ट / Mandi chart")
        if (
            type(min_price) in (int, float)
            and type(max_price) in (int, float)
            and type(modal_price) in (int, float)
            and min_price > 0
            and max_price >= min_price
            and (
                modal_price < min_price
                or modal_price > max_price
            )
        ):
            grade_note = f"{grade_note}; modal outside source range"

        rates.append({
            "id": len(rates) + 1,
            "commodity": commodity.strip(),
            "estimatedArrivalBags": row.get("estimatedArrivalBags"),
            "minPrice": min_price,
            "maxPrice": max_price,
            "modalPrice": modal_price,
            "prevDayChangePct": change_pct,
            "gradeNote": grade_note,
            "buyingBand": previous.get("buyingBand", "N/A"),
            "recommendation": previous.get("recommendation", "HOLD"),
            "lastUpdated": f"{chart_date.isoformat()}T16:00:00+05:30",
        })
    return rates


def refresh_market_rates(market):
    if not GEMINI_API_KEY:
        return jsonify({"error": "Mandi refresh is not configured."}), 503

    market_name = "Neemuch" if market == "neemuch" else "Mandsaur"
    data_file = DATA_FILE if market == "neemuch" else MANDSAUR_DATA_FILE
    fetch_chart = fetch_neemuch_chart if market == "neemuch" else fetch_mandsaur_chart
    with MANDI_REFRESH_LOCK:
        current_rates = get_current_mandi_rates(data_file)
        try:
            image_bytes, chart_date = fetch_chart()
            validate_chart_date(
                chart_date,
                max_age_days=MANDI_MAX_CHART_AGE_DAYS,
                today=datetime.now(MANDI_TIMEZONE).date(),
            )
            known_commodities = [
                rate["commodity"] for rate in current_rates or []
                if isinstance(rate, dict) and isinstance(rate.get("commodity"), str)
            ]
            chart = json.loads(extract_mandi_chart(
                image_bytes, GEMINI_API_KEY, GEMINI_MODEL, known_commodities, market_name
            ))
            rates = build_mandi_rates(chart, current_rates, chart_date)
            validate_mandi_rates(rates)
            write_mandi_rates(rates, data_file)
        except Exception as error:
            app.logger.warning(
                "request_id=%s market=%s mandi_refresh_failure=%s detail=%s",
                g.request_id,
                market,
                type(error).__name__,
                str(error),
            )
            return jsonify({
                "error": "Mandi rates could not be refreshed; existing data was kept.",
                "requestId": g.request_id,
            }), 502

    return jsonify({"status": "updated", "count": len(rates)}), 200


@app.get("/api/refresh-mandi")
@limiter.limit("3 per day")
def refresh_mandi_rates():
    return refresh_market_rates("neemuch")


@app.get("/api/refresh-mandsaur")
@limiter.limit("3 per day")
def refresh_mandsaur_rates():
    return refresh_market_rates("mandsaur")


@app.post("/api/chat")
@limiter.limit(CHAT_RATE_LIMIT)
@limiter.limit(CHAT_GLOBAL_DAILY_LIMIT, key_func=lambda: "gemini-global")
def chat():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("messages"), list):
        return jsonify({"error": "Send a messages array to continue."}), 400

    messages = payload["messages"]
    if not messages or len(messages) > MAX_CHAT_MESSAGES:
        return jsonify({"error": f"Send between 1 and {MAX_CHAT_MESSAGES} recent messages."}), 400

    validated_messages = []
    for message in messages:
        if not isinstance(message, dict) or message.get("role") not in ("user", "assistant"):
            return jsonify({"error": "Each message must have a user or assistant role."}), 400
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            return jsonify({"error": "Messages cannot be empty."}), 400
        if len(content) > MAX_CHAT_MESSAGE_CHARS:
            return jsonify({"error": f"Each message must be under {MAX_CHAT_MESSAGE_CHARS} characters."}), 400
        validated_messages.append({"role": message["role"], "content": content.strip()})

    if validated_messages[-1]["role"] != "user":
        return jsonify({"error": "The last message must be from the user."}), 400
    if not GEMINI_API_KEY:
        return jsonify({"error": "Chat is not configured yet. Add GEMINI_API_KEY to the server environment."}), 503

    try:
        answer = generate_reply(validated_messages, GEMINI_API_KEY, GEMINI_MODEL)
    except Exception as error:
        app.logger.warning(
            "request_id=%s gemini_failure=%s provider_code=%s provider_status=%s",
            g.request_id,
            type(error).__name__,
            getattr(error, "code", "unknown"),
            getattr(error, "status", "unknown"),
        )
        return jsonify({
            "error": "The assistant could not respond right now. Please try again shortly.",
            "requestId": g.request_id,
        }), 502

    return jsonify({"answer": answer, "requestId": g.request_id})


@app.get("/")
@app.get("/<path:requested_path>")
def frontend(requested_path="index.html"):
    if requested_path.startswith("api/"):
        abort(404)

    requested_file = FRONTEND_DIR / requested_path
    if requested_file.is_file():
        return send_from_directory(FRONTEND_DIR, requested_path)

    index_file = FRONTEND_DIR / "index.html"
    if index_file.is_file():
        return send_from_directory(FRONTEND_DIR, "index.html")

    return "Frontend build not found.", 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))