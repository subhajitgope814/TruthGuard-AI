

from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
import os
import joblib
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse

app = Flask(__name__)
CORS(app)

app.config["SECRET_KEY"] = "change-this-secret-key"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "model", "fake_news_model.pkl")

model = None

try:
    model = joblib.load(MODEL_PATH)
    print("TruthGuard AI Model Loaded Successfully!")
except Exception as e:
    print("Model Loading Error:", str(e))


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/health")
def health():
    return jsonify({
        "status": "success",
        "message": "TruthGuard AI Backend is running!",
        "application": "TruthGuard AI",
        "model_loaded": model is not None
    })


@app.route("/api/predict", methods=["POST"])
def predict():

    if model is None:
        return jsonify({
            "status": "error",
            "message": "Model is not loaded"
        }), 500

    data = request.get_json(silent=True) or {}
    news_text = data.get("text", "").strip()

    if len(news_text) < 20:
        return jsonify({
            "status": "error",
            "message": "Please enter at least 20 characters."
        }), 400

    prediction = int(model.predict([news_text])[0])
    probabilities = model.predict_proba([news_text])[0]

    confidence = round(float(max(probabilities)) * 100, 2)

    return jsonify({
        "status": "success",
        "prediction": "REAL NEWS" if prediction == 1 else "FAKE NEWS",
        "confidence": confidence
    })


# URL NEWS DETECTION API
@app.route("/api/predict-url", methods=["POST"])
def predict_url():

    if model is None:
        return jsonify({
            "status": "error",
            "message": "Machine Learning Model is not loaded."
        }), 500

    data = request.get_json(silent=True) or {}
    url = data.get("url", "").strip()

    parsed_url = urlparse(url)

    if parsed_url.scheme not in ["http", "https"] or not parsed_url.netloc:
        return jsonify({
            "status": "error",
            "message": "Please enter a valid HTTP or HTTPS news URL."
        }), 400

    # Block local/private network destinations
    try:
        import ipaddress
        import socket

        hostname = parsed_url.hostname

        if not hostname:
            raise ValueError("Invalid hostname")

        addresses = socket.getaddrinfo(hostname, None)

        for address in addresses:
            ip = ipaddress.ip_address(address[4][0])
            if not ip.is_global:
                raise ValueError("Private or local addresses are not allowed")

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0"
        }

        response = requests.get(
            url,
            headers=headers,
            timeout=15,
            allow_redirects=False
        )

        response.raise_for_status()

        if "text/html" not in response.headers.get("Content-Type", "").lower():
            return jsonify({
                "status": "error",
                "message": "This URL does not appear to contain an HTML news article."
            }), 400

        soup = BeautifulSoup(response.text, "html.parser")

        for tag in soup([
            "script", "style", "nav", "footer",
            "header", "aside", "noscript"
        ]):
            tag.decompose()

        article = soup.find("article") or soup.find("main") or soup

        paragraphs = article.find_all("p")

        news_text = " ".join(
            paragraph.get_text(" ", strip=True)
            for paragraph in paragraphs
        )

        if len(news_text.strip()) < 100:
            return jsonify({
                "status": "error",
                "message": "Could not extract enough news text from this URL."
            }), 400

        prediction = int(model.predict([news_text])[0])
        probabilities = model.predict_proba([news_text])[0]

        confidence = round(float(max(probabilities)) * 100, 2)

        return jsonify({
            "status": "success",
            "prediction": "REAL NEWS" if prediction == 1 else "FAKE NEWS",
            "confidence": confidence,
            "message": "News article extracted and analyzed successfully."
        })

    except requests.exceptions.RequestException:
        return jsonify({
            "status": "error",
            "message": "Unable to access this news URL. Please try another public news article."
        }), 400

    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 400


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)

