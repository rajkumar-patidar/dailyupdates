import json
import os
from pathlib import Path

from flask import Flask, abort, jsonify, send_from_directory


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT_DIR / "public" / "assets" / "data" / "mandi-rates.json"
FRONTEND_DIR = ROOT_DIR / "dist" / "daily-update" / "browser"

app = Flask(__name__, static_folder=None)


@app.get("/api/health")
def health():
    return jsonify({"status": "ok"})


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