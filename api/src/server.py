import os

from dotenv import load_dotenv

load_dotenv(".env.local")
os.environ["NLTK_DATA"] = "./nltk_data"

from . import monitoring

from flask import Flask, request, jsonify
from flask_cors import CORS, cross_origin

from .errors import PublicError
from .summarizers.all import SUMMARIZERS
from .article import summarize_article
from .video import summarize_video
from .limits import MAX_URL_LENGTH, check_client_limits, summary_slots
from .scraping.video import is_video_url


application = Flask(__name__)
if os.environ.get("CORS_ORIGIN"):
    CORS(application, origins=os.environ["CORS_ORIGIN"])
else:
    CORS(application)


@cross_origin()
@application.errorhandler(PublicError)
def public_error(error):
    return jsonify({"error": error.message, "code": error.code}), error.status


@cross_origin()
@application.errorhandler(500)
def generic_error(_e):
    return jsonify({"error": "Internal server error"}), 500


@application.route("/healthz")
def healthz():
    return "OK"


@application.route("/errorz")
def errorz():
    raise Exception("This is a test error")


@application.route("/summarize")
def summarize():
    check_client_limits(request)

    url = request.args.get("url", "").strip()
    if not url:
        raise PublicError("Please enter a link to summarize.", status=400)
    if len(url) > MAX_URL_LENGTH:
        raise PublicError("That link is too long.", status=400)
    url = "https://" + url.removeprefix("http://").removeprefix("https://")
    algorithm_key = request.args.get("algorithm", "lsa").lower()

    if algorithm_key == "llm":
        # No longer offered, but old copies of the webapp may still ask for it
        algorithm_key = "lsa"
    if algorithm_key not in SUMMARIZERS:
        raise PublicError("Invalid summarization algorithm", status=400)
    summarizer = SUMMARIZERS[algorithm_key]

    if not summary_slots.acquire(timeout=10):
        raise PublicError(
            "The server is busy. Please try again in a minute.", status=503
        )
    try:
        # Copy the result, because the original stays in the cache
        if is_video_url(url):
            data = {**summarize_video(url, summarizer), "type": "video"}
        else:
            data = {**summarize_article(url, summarizer), "type": "article"}
    finally:
        summary_slots.release()

    data.setdefault("algorithm", summarizer.algorithm_name())
    data.setdefault("url", url)
    data.setdefault("title", url)

    return jsonify(data)
