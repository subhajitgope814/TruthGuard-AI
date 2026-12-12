
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS

import os
import re
import sqlite3
import tempfile
import subprocess
import ipaddress
import socket

import cv2
import joblib
import requests
import imageio_ffmpeg
import pytesseract

from PIL import Image
from bs4 import BeautifulSoup
from urllib.parse import urlparse


# ==========================================
# FLASK CONFIGURATION
# ==========================================

app = Flask(__name__)
CORS(app)

app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_PATH = os.path.join(
    BASE_DIR,
    "model",
    "fake_news_model.pkl"
)

DATABASE_PATH = os.path.join(
    BASE_DIR,
    "truthguard_stats.db"
)

# ==========================================
# TESSERACT CONFIGURATION
# ==========================================

TESSERACT_PATH = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

if os.path.exists(TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH


# ==========================================
# LOAD MACHINE LEARNING MODEL
# ==========================================

model = None

try:
    if os.path.exists(MODEL_PATH):
        model = joblib.load(MODEL_PATH)
        print("Machine Learning Model Loaded Successfully!")
    else:
        print("WARNING: Model file not found:", MODEL_PATH)

except Exception as e:
    print("Model loading error:", str(e))


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_db_connection():

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    return connection


# ==========================================
# INITIALIZE DATABASE
# PRESERVE EXISTING HISTORY
# ==========================================

def initialize_database():

    connection = get_db_connection()

    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS analysis_stats (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            prediction TEXT NOT NULL,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            analysis_type TEXT DEFAULT 'TEXT',

            source TEXT,

            news_content TEXT,

            confidence REAL

        )
    """)

    cursor.execute(
        "PRAGMA table_info(analysis_stats)"
    )

    existing_columns = [
        row["name"] for row in cursor.fetchall()
    ]

    required_columns = {
        "analysis_type": "TEXT DEFAULT 'TEXT'",
        "source": "TEXT",
        "news_content": "TEXT",
        "confidence": "REAL"
    }

    for column, column_type in required_columns.items():

        if column not in existing_columns:

            cursor.execute(
                f"ALTER TABLE analysis_stats ADD COLUMN {column} {column_type}"
            )

    connection.commit()
    connection.close()

    print("Database initialized successfully!")


initialize_database()


# ==========================================
# ERROR RESPONSE
# ==========================================

def error_response(message, status_code=400):

    return jsonify({
        "status": "error",
        "message": message
    }), status_code


# ==========================================
# SAVE ANALYSIS TO DATABASE
# ==========================================

def save_analysis(
    prediction,
    analysis_type,
    source,
    news_content,
    confidence
):

    connection = get_db_connection()

    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO analysis_stats
        (
            prediction,
            analysis_type,
            source,
            news_content,
            confidence
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        prediction,
        analysis_type,
        source,
        news_content[:10000],
        confidence
    ))

    connection.commit()
    connection.close()


# ==========================================
# MACHINE LEARNING PREDICTION
# ==========================================

def get_prediction(
    news_text,
    analysis_type="TEXT",
    source="Text Input"
):

    if model is None:

        raise Exception(
            "Machine Learning model is not loaded."
        )

    news_text = str(news_text).strip()

    if not news_text:

        raise ValueError(
            "Please provide news content."
        )

    prediction_result = model.predict([news_text])[0]

    prediction_label = str(prediction_result).strip().upper()

    # ======================================
    # NORMALIZE MODEL LABEL
    # ======================================

    if prediction_label in [
        "FAKE",
        "FAKE NEWS",
        "FALSE",
        "0"
    ]:

        prediction = "FAKE NEWS"

    elif prediction_label in [
        "REAL",
        "REAL NEWS",
        "TRUE",
        "1"
    ]:

        prediction = "REAL NEWS"

    else:

        prediction = prediction_label

    # ======================================
    # CONFIDENCE
    # ======================================

    confidence = 0.0

    if hasattr(model, "predict_proba"):

        probabilities = model.predict_proba(
            [news_text]
        )[0]

        confidence = float(max(probabilities)) * 100

    elif hasattr(model, "decision_function"):

        confidence = 50.0

    else:

        confidence = 100.0

    confidence = round(confidence, 2)

    # ======================================
    # SAVE RESULT
    # ======================================

    save_analysis(
        prediction,
        analysis_type,
        source,
        news_text,
        confidence
    )

    return {
        "status": "success",
        "prediction": prediction,
        "confidence": confidence,
        "analysis_type": analysis_type,
        "message": "News analyzed successfully."
    }


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():

    return render_template("index.html")


# ==========================================
# HEALTH CHECK
# ==========================================

@app.route("/api/health")
def health():

    return jsonify({
        "status": "success",
        "message": "TruthGuard AI is running.",
        "model_loaded": model is not None
    })


# ==========================================
# TEXT NEWS ANALYSIS
# ==========================================

@app.route("/api/predict", methods=["POST"])
def predict_text():

    try:

        data = request.get_json(silent=True) or {}

        news_text = str(
            data.get("text", "")
        ).strip()

        if not news_text:

            return error_response(
                "Please enter news text."
            )

        result = get_prediction(
            news_text,
            "TEXT",
            "Text Input"
        )

        return jsonify(result)

    except Exception as e:

        return error_response(
            str(e),
            500
        )


# ==========================================
# URL SAFETY CHECK
# ==========================================

def is_safe_url(url):

    try:

        parsed = urlparse(url)

        if parsed.scheme not in ["http", "https"]:
            return False

        if not parsed.hostname:
            return False

        hostname = parsed.hostname.lower()

        if hostname in ["localhost"]:
            return False

        try:

            ip = ipaddress.ip_address(hostname)

            if not ip.is_global:
                return False

        except ValueError:

            addresses = socket.getaddrinfo(
                hostname,
                None
            )

            for address in addresses:

                resolved_ip = ipaddress.ip_address(
                    address[4][0]
                )

                if not resolved_ip.is_global:
                    return False

        return True

    except Exception:

        return False


# ==========================================
# URL NEWS ANALYSIS
# ==========================================

@app.route("/api/predict-url", methods=["POST"])
def predict_url():

    try:

        data = request.get_json(silent=True) or {}

        url = str(
            data.get("url", "")
        ).strip()

        if not url:

            return error_response(
                "Please enter a news URL."
            )

        if not is_safe_url(url):

            return error_response(
                "Invalid or unsupported URL."
            )

        headers = {
            "User-Agent": "Mozilla/5.0 TruthGuardAI"
        }

        response = requests.get(
            url,
            headers=headers,
            timeout=15,
            allow_redirects=False,
            stream=True
        )

        response.raise_for_status()

        content_type = response.headers.get(
            "Content-Type",
            ""
        ).lower()

        if "text/html" not in content_type:

            response.close()

            return error_response(
                "The URL does not contain an HTML news page."
            )

        content_length = response.headers.get(
            "Content-Length"
        )

        if content_length:

            try:

                if int(content_length) > 5 * 1024 * 1024:

                    response.close()

                    return error_response(
                        "News webpage is too large."
                    )

            except ValueError:
                pass

        html_content = response.raw.read(
            5 * 1024 * 1024 + 1
        )

        response.close()

        if len(html_content) > 5 * 1024 * 1024:

            return error_response(
                "News webpage is too large."
            )

        soup = BeautifulSoup(
            html_content,
            "html.parser"
        )

        for element in soup([
            "script",
            "style",
            "nav",
            "footer",
            "header",
            "noscript"
        ]):

            element.decompose()

        news_text = soup.get_text(
            separator=" ",
            strip=True
        )

        news_text = re.sub(
            r"\s+",
            " ",
            news_text
        )

        if not news_text:

            return error_response(
                "No readable news content found."
            )

        result = get_prediction(
            news_text,
            "URL",
            url
        )

        result["extracted_text"] = news_text[:1500]

        return jsonify(result)

    except requests.RequestException as e:

        return error_response(
            "Unable to access URL: " + str(e),
            400
        )

    except Exception as e:

        return error_response(
            str(e),
            500
        )


# ==========================================
# IMAGE NEWS ANALYSIS
# ==========================================

@app.route("/api/predict-image", methods=["POST"])
def predict_image():

    if model is None:

        return error_response(
            "Machine Learning model is not loaded.",
            500
        )

    uploaded_file = request.files.get("file")

    if not uploaded_file or not uploaded_file.filename:

        return error_response(
            "Please upload an image."
        )

    filename = os.path.basename(
        uploaded_file.filename
    )

    allowed_extensions = {
        "png",
        "jpg",
        "jpeg",
        "webp",
        "bmp",
        "tif",
        "tiff"
    }

    if "." not in filename:

        return error_response(
            "Invalid image filename."
        )

    extension = filename.rsplit(".", 1)[-1].lower()

    if extension not in allowed_extensions:

        return error_response(
            "Unsupported image format."
        )

    try:

        image_bytes = uploaded_file.read()

        if len(image_bytes) > 50 * 1024 * 1024:

            return error_response(
                "Image file is too large."
            )

        image = Image.open(
            __import__("io").BytesIO(image_bytes)
        )

        image = image.convert("RGB")

        extracted_text = pytesseract.image_to_string(
            image,
            config="--psm 6"
        ).strip()

        if not extracted_text:

            return error_response(
                "No readable text found in the image."
            )

        result = get_prediction(
            extracted_text,
            "IMAGE",
            filename
        )

        result["extracted_text"] = extracted_text[:1500]

        result["message"] = (
            "Image text extracted and analyzed successfully."
        )

        return jsonify(result)

    except Exception as e:

        return error_response(
            "Image analysis failed: " + str(e),
            400
        )


# ==========================================
# VIDEO / REEL ANALYSIS
# ==========================================

@app.route("/api/predict-video", methods=["POST"])
def predict_video():

    if model is None:

        return error_response(
            "Machine Learning model is not loaded.",
            500
        )

    uploaded_file = request.files.get("file")

    if not uploaded_file or not uploaded_file.filename:

        return error_response(
            "Please upload a video or transcript."
        )

    filename = os.path.basename(
        uploaded_file.filename
    )

    if "." not in filename:

        return error_response(
            "Invalid file filename."
        )

    extension = filename.rsplit(".", 1)[-1].lower()

    video_extensions = {
        "mp4",
        "avi",
        "mov",
        "mkv",
        "webm"
    }

    text_extensions = {
        "txt",
        "srt",
        "vtt"
    }

    if extension not in video_extensions | text_extensions:

        return error_response(
            "Unsupported video or transcript format."
        )

    original_path = None
    compressed_path = None

    extracted_text = ""

    try:

        # ==================================
        # TRANSCRIPT FILE
        # ==================================

        if extension in text_extensions:

            transcript = uploaded_file.read()

            if len(transcript) > 5 * 1024 * 1024:

                return error_response(
                    "Transcript file is too large."
                )

            extracted_text = transcript.decode(
                "utf-8-sig",
                errors="ignore"
            ).strip()

        # ==================================
        # VIDEO UPLOAD
        # ==================================

        else:

            with tempfile.NamedTemporaryFile(
                delete=False,
                suffix="." + extension
            ) as temp_file:

                uploaded_file.save(temp_file)

                original_path = temp_file.name

            compressed_file = tempfile.NamedTemporaryFile(
                delete=False,
                suffix="_compressed.mp4"
            )

            compressed_path = compressed_file.name

            compressed_file.close()

            # ==================================
            # AUTOMATIC VIDEO COMPRESSION
            # ==================================

            ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()

            command = [
                ffmpeg_path,
                "-y",
                "-i",
                original_path,
                "-vf",
                "scale=w='min(1280,iw)':h=-2",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "28",
                "-pix_fmt",
                "yuv420p",
                "-an",
                "-movflags",
                "+faststart",
                compressed_path
            ]

            process = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=900
            )

            if process.returncode != 0:

                return error_response(
                    "Video compression failed: "
                    + process.stderr[-1000:],
                    400
                )

            if (
                not os.path.exists(compressed_path)
                or os.path.getsize(compressed_path) == 0
            ):

                return error_response(
                    "Compressed video was not created."
                )

            print(
                "Original video size:",
                round(
                    os.path.getsize(original_path) / (1024 * 1024),
                    2
                ),
                "MB"
            )

            print(
                "Compressed video size:",
                round(
                    os.path.getsize(compressed_path) / (1024 * 1024),
                    2
                ),
                "MB"
            )

            # ==================================
            # VIDEO FRAME OCR
            # ==================================

            video = cv2.VideoCapture(
                compressed_path
            )

            if not video.isOpened():

                video.release()

                return error_response(
                    "Could not open compressed video."
                )

            try:

                fps = video.get(
                    cv2.CAP_PROP_FPS
                )

                frame_count = video.get(
                    cv2.CAP_PROP_FRAME_COUNT
                )

                if fps <= 0 or frame_count <= 0:

                    return error_response(
                        "Unable to read video information."
                    )

                duration = frame_count / fps

                sample_count = min(
                    15,
                    max(1, int(duration) + 1)
                )

                for i in range(sample_count):

                    timestamp = (
                        i * duration / sample_count
                        if sample_count > 1
                        else 0
                    )

                    video.set(
                        cv2.CAP_PROP_POS_MSEC,
                        timestamp * 1000
                    )

                    success, frame = video.read()

                    if not success:
                        continue

                    frame_rgb = cv2.cvtColor(
                        frame,
                        cv2.COLOR_BGR2RGB
                    )

                    frame_image = Image.fromarray(
                        frame_rgb
                    )

                    frame_text = pytesseract.image_to_string(
                        frame_image,
                        config="--psm 6"
                    )

                    if frame_text.strip():

                        extracted_text += (
                            "\n" + frame_text.strip()
                        )

            finally:

                video.release()

        # ==================================
        # CHECK EXTRACTED TEXT
        # ==================================

        if not extracted_text.strip():

            return error_response(
                "No readable news text found in the video or transcript."
            )

        # ==================================
        # MACHINE LEARNING PREDICTION
        # ==================================

        result = get_prediction(
            extracted_text,
            "VIDEO",
            filename
        )

        result["message"] = (
            "Video compressed, text extracted, analyzed and saved successfully."
        )

        result["extracted_text"] = extracted_text[:1500]

        return jsonify(result)

    except subprocess.TimeoutExpired:

        return error_response(
            "Video compression took too long. Try a shorter video.",
            400
        )

    except Exception as e:

        return error_response(
            "Video analysis failed: " + str(e),
            400
        )

    finally:

        if original_path and os.path.exists(original_path):

            try:
                os.remove(original_path)

            except OSError:
                pass

        if compressed_path and os.path.exists(compressed_path):

            try:
                os.remove(compressed_path)

            except OSError:
                pass


# ==========================================
# DASHBOARD STATISTICS
# ==========================================

@app.route("/api/stats", methods=["GET"])
def dashboard_stats():

    try:

        connection = get_db_connection()

        cursor = connection.cursor()

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM analysis_stats
        """)

        total = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM analysis_stats
            WHERE UPPER(prediction) LIKE '%REAL%'
        """)

        real = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM analysis_stats
            WHERE UPPER(prediction) LIKE '%FAKE%'
        """)

        fake = cursor.fetchone()["total"]

        connection.close()

        return jsonify({
            "status": "success",
            "total": total,
            "real": real,
            "fake": fake,
            "model_loaded": model is not None
        })

    except Exception as e:

        return error_response(
            str(e),
            500
        )


# ==========================================
# ANALYSIS HISTORY
# ==========================================

@app.route("/api/history", methods=["GET"])
def analysis_history():

    try:

        connection = get_db_connection()

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                id,
                prediction,
                created_at,
                analysis_type,
                source,
                news_content,
                confidence

            FROM analysis_stats

            ORDER BY id DESC

            LIMIT 100
        """)

        rows = cursor.fetchall()

        history = []

        for row in rows:

            history.append({
                "id": row["id"],
                "prediction": row["prediction"],
                "created_at": row["created_at"],
                "analysis_type": row["analysis_type"],
                "source": row["source"],
                "news_content": row["news_content"],
                "confidence": row["confidence"]
            })

        connection.close()

        return jsonify({
            "status": "success",
            "history": history,
            "total": len(history)
        })

    except Exception as e:

        return error_response(
            str(e),
            500
        )


# ==========================================
# FILE TOO LARGE ERROR
# ==========================================

@app.errorhandler(413)
def file_too_large(error):

    return error_response(
        "Uploaded file is too large.",
        413
    )


# ==========================================
# MAIN APPLICATION
# ==========================================

if __name__ == "__main__":

    print("\n====================================")
    print("       TRUTHGUARD AI SERVER")
    print("====================================")

    print("Model Loaded:", model is not None)

    print("Database:", DATABASE_PATH)

    print("Server: http://127.0.0.1:5000")

    print("====================================\n")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )
