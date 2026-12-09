from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge

from backend.analyzer import analyze_text
from backend.document_reader import (
    extract_document_text,
    DocumentReadError
)

app = Flask(__name__)

MAX_FILE_SIZE = 5 * 1024 * 1024

# Allow multipart request overhead in addition to the actual file limit.
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE + (64 * 1024)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


@app.route("/", methods=["GET"])
def home():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/style.css", methods=["GET"])
def stylesheet():
    return send_from_directory(FRONTEND_DIR, "style.css")


@app.route("/script.js", methods=["GET"])
def javascript():
    return send_from_directory(FRONTEND_DIR, "script.js")


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "healthy",
        "server": "Flask",
        "message": "Backend is responding correctly"
    })


@app.route("/analyze", methods=["POST"])
def analyze_document():
    try:
        if "file" in request.files:
            uploaded_file = request.files["file"]

            if not uploaded_file.filename:
                return jsonify({
                    "error": "No filename provided"
                }), 400

            try:
                raw_data = uploaded_file.read(MAX_FILE_SIZE + 1)
            finally:
                uploaded_file.close()

            if not raw_data:
                return jsonify({
                    "error": "The file is empty"
                }), 400

            if len(raw_data) > MAX_FILE_SIZE:
                return jsonify({
                    "error": "File exceeds the 5 MB limit"
                }), 413

            text = extract_document_text(
                uploaded_file.filename,
                raw_data
            )

        elif request.is_json:
            data = request.get_json(silent=True)

            if not isinstance(data, dict):
                return jsonify({
                    "error": "JSON body must be a valid object"
                }), 400

            text = data.get("text", "")

            if not isinstance(text, str):
                return jsonify({
                    "error": "Text must be a string"
                }), 400

        else:
            return jsonify({
                "error": "Upload a TXT, PDF or DOCX file, or send JSON containing text"
            }), 400

        if not text.strip():
            return jsonify({
                "error": "No readable text provided"
            }), 400

        results = analyze_text(text)

        return jsonify({
            "status": "success",
            "analysis": results
        }), 200

    except DocumentReadError as error:
        return jsonify({
            "error": str(error)
        }), 400

    except RequestEntityTooLarge:
        return jsonify({
            "error": "Request exceeds the allowed size limit"
        }), 413

    except Exception:
        app.logger.exception("Analysis failed")
        return jsonify({
            "error": "Document analysis failed"
        }), 500


@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "error": "Request exceeds the allowed size limit"
    }), 413


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
