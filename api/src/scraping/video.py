from functools import lru_cache
import os
import re
import tempfile
from urllib.parse import urlsplit

from yt_dlp import YoutubeDL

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


@lru_cache(maxsize=128)
def scrape_video(url) -> tuple[str, str, str]:
    """
    Fetches video subtitles and title from a given URL.
    Returns the title, the video's address, and the subtitles as SRT.
    """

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
