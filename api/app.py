import json
import os
import time
import uuid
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
    MAX_CHAT_MESSAGE_CHARS,
    MAX_CHAT_MESSAGES,
    MAX_CHAT_REQUEST_BYTES,
)
from api.gemini_service import generate_reply


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT_DIR / "public" / "assets" / "data" / "mandi-rates.json"
FRONTEND_DIR = ROOT_DIR / "dist" / "daily-update" / "browser"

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
    return jsonify({"error": "Chat request limit reached. Please try again later."}), 429


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "chatConfigured": bool(GEMINI_API_KEY)})


@app.get("/api/mandi-rates")
def mandi_rates():
    try:
        with DATA_FILE.open(encoding="utf-8") as data_file:
            rates = json.load(data_file)
    except (OSError, json.JSONDecodeError):
        app.logger.exception("Unable to load mandi rates from %s", DATA_FILE)
        return jsonify({"error": "Mandi rates are temporarily unavailable."}), 500

    if not isinstance(rates, list):
        return jsonify({"error": "Mandi rates data must be a JSON array."}), 500

    return jsonify(rates)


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