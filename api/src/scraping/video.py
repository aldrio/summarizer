from functools import lru_cache
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import parse_qs, urlsplit

from yt_dlp import YoutubeDL

# Captions for the home page samples, written by save_captions.py
SAVED_CAPTIONS = Path(__file__).parents[2] / "saved_captions"

# The only hosts yt-dlp is used for. Everything else goes through safe_fetch.
YOUTUBE_HOSTS = {"youtube.com", "m.youtube.com", "youtu.be"}
VIDEO_HOSTS = YOUTUBE_HOSTS | {
    "vimeo.com",
    "dailymotion.com",
    "twitch.tv",
}

# Extractors yt-dlp may use. Leaving out "generic" matters, because it would
# download from any address a page points to.
EXTRACTORS = ["youtube.*", "vimeo.*", "dailymotion.*", "twitch.*"]

MAX_SUBTITLES_BYTES = 3_000_000


class NoSubtitlesError(Exception):
    """The video has no English subtitles"""


class NoVideoError(Exception):
    """The site gave us nothing, and this is what yt-dlp said about it"""


class WarningCollector:
    """
    Keeps yt-dlp's warnings. Because we ignore missing video files, yt-dlp only
    warns when a site turns us away, instead of failing.
    """

    def __init__(self):
        self.warnings: list[str] = []

    def debug(self, message):
        pass

    def warning(self, message):
        self.warnings.append(message)

    def error(self, message):
        self.warnings.append(message)


def is_playable(video_format: dict) -> bool:
    """
    Whether a format has picture or sound. YouTube's preview thumbnails are
    listed as formats too, even when it refuses to show us the video.
    """
    return not (
        video_format.get("vcodec") == "none" and video_format.get("acodec") == "none"
    )


def is_on_hosts(url: str, hosts: set[str]) -> bool:
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").removeprefix("www.")
    except ValueError:
        return False
    return host in hosts and len(parts.path) > 1


def is_video_url(url: str) -> bool:
    return is_on_hosts(url, VIDEO_HOSTS)


def is_youtube_url(url: str) -> bool:
    return is_on_hosts(url, YOUTUBE_HOSTS)


def youtube_id(url: str) -> str | None:
    """The video's ID, or None if this isn't a link to a YouTube video"""
    if not is_youtube_url(url):
        return None
    parts = urlsplit(url)
    if parts.hostname.endswith("youtu.be"):
        video_id = parts.path.strip("/")
    else:
        video_id = parse_qs(parts.query).get("v", [""])[0]
    return video_id if re.fullmatch(r"[\w-]{11}", video_id) else None


@lru_cache(maxsize=128)
def scrape_video(url) -> tuple[str, str, str]:
    """
    Returns the title, the video's address, and the subtitles as SRT.
    Uses saved captions if we have them, because YouTube often blocks our server.
    """
    video_id = youtube_id(url)
    path = SAVED_CAPTIONS / f"{video_id}.json"
    if video_id and path.exists():
        saved = json.loads(path.read_text(encoding="utf8"))
        return saved["title"], saved["url"], saved["captions"]
    return download_captions(url)


def download_captions(url) -> tuple[str, str, str]:
    """
    Fetches video subtitles and title from a given URL.
    Returns the title, the video's address, and the subtitles as SRT.
    """

    log = WarningCollector()
    with tempfile.TemporaryDirectory() as directory:
        options = {
            "skip_download": True,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": ["en"],
            "subtitlesformat": "srt/vtt",
            # We only want subtitles, so missing video files don't matter
            "ignore_no_formats_error": True,
            "outtmpl": os.path.join(directory, "video"),
            "allowed_extractors": EXTRACTORS,
            "noplaylist": True,
            "playlist_items": "1",
            "cachedir": False,
            "quiet": True,
            "logger": log,
            "noprogress": True,
            # Fail quickly instead of retrying a site that says no
            "socket_timeout": 10,
            "retries": 1,
            "extractor_retries": 0,
        }

        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)

        for extension in ("srt", "vtt"):
            path = os.path.join(directory, f"video.en.{extension}")
            if os.path.exists(path):
                if os.path.getsize(path) > MAX_SUBTITLES_BYTES:
                    raise Exception("subtitles too large")
                with open(path, "r", encoding="utf8") as file:
                    raw_subs = file.read()
                break
        else:
            # A video we can really see always has formats, even without subtitles
            if not any(is_playable(f) for f in info.get("formats") or []):
                raise NoVideoError("; ".join(log.warnings) or "no video data")
            raise NoSubtitlesError("no English subtitles")

    if extension == "vtt":
        raw_subs = vtt_to_srt(raw_subs)

    return info.get("title") or url, info.get("webpage_url") or url, raw_subs


def vtt_to_srt(vtt: str) -> str:
    """
    Converts WebVTT subtitles to the SRT format SimpleSrt reads
    """

    def fix_timing(match):
        times = []
        for hours, rest, milliseconds in (match.groups()[:3], match.groups()[3:]):
            times.append(f"{hours or '00:'}{rest},{milliseconds}")
        return " --> ".join(times)

    time = r"(\d+:)?(\d{2}:\d{2})\.(\d{3})"
    srt = re.sub(rf"^{time}[ \t]+-->[ \t]+{time}.*$", fix_timing, vtt, flags=re.M)
    # Remove styling tags such as <c> and <00:00:01.000>
    return re.sub(r"<[^>\n]+>", "", srt)
