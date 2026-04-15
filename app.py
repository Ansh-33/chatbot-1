import os
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import requests


def load_dotenv_file():
    env_path = Path(".env")
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key and key not in os.environ:
            os.environ[key] = value


load_dotenv_file()


def get_api_key(payload):
    header_key = request.headers.get("X-OpenRouter-Key", "").strip()
    body_key = (payload.get("apiKey") or "").strip()
    env_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    return header_key or body_key or env_key

app = Flask(__name__)
CORS(app)

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-3.5-turbo")


@app.route("/")
def index():
    return send_from_directory(".", "index.html")


@app.route("/api", methods=["POST", "OPTIONS"])
def handle_request():
    if request.method == "OPTIONS":
        return jsonify({}), 200

    payload = request.get_json(silent=True) or {}
    user_text = (payload.get("text") or "").strip()
    api_key = get_api_key(payload)

    if not api_key:
        return jsonify({
            "reply": "Missing OpenRouter key. Add OPENROUTER_API_KEY to .env or paste your key into the page settings."
        }), 500

    if not user_text:
        return jsonify({"reply": "Please send a message before asking the AI."}), 400

    try:
        response = requests.post(
            OPENROUTER_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": OPENROUTER_MODEL,
                "messages": [{"role": "user", "content": user_text}],
            },
            timeout=30,
        )
        result = response.json()
    except requests.Timeout:
        return jsonify({"reply": "The AI service took too long to respond. Please try again."}), 504
    except requests.RequestException:
        return jsonify({"reply": "Could not reach the AI service right now."}), 502
    except ValueError:
        return jsonify({"reply": "The AI service returned an unreadable response."}), 502

    if response.ok and "choices" in result:
        ai_reply = result["choices"][0]["message"]["content"]
        return jsonify({"reply": ai_reply})

    if "error" in result:
        ai_reply = result["error"].get("message", "Unexpected API error")
    else:
        ai_reply = "Unexpected response from the AI service."

    return jsonify({"reply": ai_reply}), response.status_code or 502


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=os.getenv("FLASK_DEBUG") == "1")
