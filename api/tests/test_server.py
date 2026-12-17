import json
from unittest.mock import Mock

import pytest

from src import article, limits, server, video
from src.scraping.safe_fetch import BadStatusError, FetchTimeoutError
from src.scraping import video as video_scraper
from src.scraping.video import NoSubtitlesError, is_video_url, vtt_to_srt, youtube_id

PAGE = (
    "<html><head><title>Cats &amp; dogs</title>"
    '<meta property="og:image" content="/cat.jpg"></head><body>'
    + "".join(
        f"<p>Cats chase mouse number {i}. Dogs sleep well.</p>" for i in range(20)
    )
    + "</body></html>"
).encode()


def serve(monkeypatch, body=PAGE):
    fetch = Mock(return_value=(body, "utf-8", "https://example.com/story"))
    fetch.cache_clear = lambda: None
    monkeypatch.setattr(article, "fetch_page", fetch)
    return fetch


def summarize(client, url="example.com/story", algorithm="lsa"):
    return client.get("/summarize", query_string={"url": url, "algorithm": algorithm})


@pytest.mark.parametrize("algorithm", ["lsa", "tf_idf"])
def test_article(client, monkeypatch, algorithm):
    serve(monkeypatch)
    response = summarize(client, algorithm=algorithm)
    assert response.status_code == 200
    data = response.json
    assert data["type"] == "article"
    assert data["title"] == "Cats & dogs"
    assert data["image"] == "https://example.com/cat.jpg"
    assert data["icon"] == "https://example.com/favicon.ico"
    assert data["summary"]
    assert data["truncated"] is False


def test_retired_llm_option_uses_lsa(client, monkeypatch):
    serve(monkeypatch)
    response = summarize(client, algorithm="llm")
    assert response.status_code == 200
    assert response.json["algorithm"] == "LSA"


def test_long_text_is_cut(client, monkeypatch):
    serve(monkeypatch, b"<p>" + b"A short sentence here. " * 10_000 + b"</p>")
    summarizer = Mock(wraps=server.SUMMARIZERS["tf_idf"])
    monkeypatch.setitem(server.SUMMARIZERS, "tf_idf", summarizer)
    assert summarize(client, algorithm="tf_idf").json["truncated"] is True
    paragraphs = summarizer.summarize_article.call_args.args[0]
    assert sum(len(s) for p in paragraphs for s in p) <= limits.MAX_TEXT_LENGTH


def test_rate_limit(client, monkeypatch):
    serve(monkeypatch)
    statuses = [summarize(client).status_code for _ in range(11)]
    assert statuses == [200] * 10 + [429]


def test_bad_requests(client):
    assert summarize(client, "").status_code == 400
    assert summarize(client, "example.com/" + "a" * 3000).status_code == 400
    assert summarize(client, algorithm="nope").status_code == 400
    assert summarize(client, "127.0.0.1/").status_code == 400


@pytest.mark.parametrize(
    "error, status, words",
    [
        (BadStatusError(403), 422, "automated tools"),
        (BadStatusError(404), 422, "doesn't exist"),
        (FetchTimeoutError(), 504, "too long"),
    ],
)
def test_article_errors(client, monkeypatch, error, status, words):
    serve(monkeypatch).side_effect = error
    response = summarize(client)
    assert response.status_code == status
    assert words in response.json["error"]


def test_page_without_text(client, monkeypatch):
    serve(monkeypatch, b"<html><body></body></html>")
    assert summarize(client).status_code == 422


@pytest.mark.parametrize(
    "site, error, words, code",
    [
        (
            "youtube",
            Exception("Sign in to confirm you're not a bot"),
            "YouTube has since blocked",
            "youtube_blocked",
        ),
        ("youtube", TimeoutError(), "took too long", None),
        ("youtube", Exception("glitch"), "Couldn't read this video", None),
        ("youtube", NoSubtitlesError(), "no English subtitles", None),
        ("youtube", Exception("Video unavailable"), "private or unavailable", None),
        (
            "dailymotion",
            Exception("HTTP Error 403: Forbidden"),
            "Couldn't read this video",
            None,
        ),
    ],
)
def test_video_errors(client, monkeypatch, site, error, words, code):
    monkeypatch.setattr(video, "scrape_video", Mock(side_effect=error))
    response = summarize(client, f"www.{site}.com/watch?v=abc")
    assert words in response.json["error"]
    assert response.json["code"] == code


@pytest.mark.parametrize("count", [1, 4, 30])
@pytest.mark.parametrize("algorithm", ["lsa", "tf_idf"])
def test_video_without_punctuation(client, monkeypatch, algorithm, count):
    vtt = "WEBVTT\n\n" + "".join(
        f"00:{i:02d}.000 --> 00:{i:02d}.900 align:start\n"
        f"<c>we talk</c> about subject number {i}\n\n"
        for i in range(count)
    )
    monkeypatch.setattr(
        video,
        "scrape_video",
        lambda url: ("Talk", "https://www.youtube.com/watch?v=abc", vtt_to_srt(vtt)),
    )
    response = summarize(client, "youtu.be/abc", algorithm)
    assert response.status_code == 200
    assert response.json["type"] == "video"
    assert response.json["summary"][0]["text"].startswith("we talk")


@pytest.mark.parametrize(
    "warning, formats, words",
    [
        ("Sign in to confirm you’re not a bot", [], "YouTube has since blocked"),
        (
            "Sign in to confirm you're not a bot",
            [{"format_id": "sb0", "vcodec": "none", "acodec": "none"}],
            "YouTube has since blocked",
        ),
        ("YouTube is requiring a captcha challenge", [], "YouTube has since blocked"),
        ("Something odd", [], "Couldn't read this video"),
        ("", [{"format_id": "1"}], "no English subtitles"),
    ],
)
def test_youtube_refusal_is_not_called_missing_subtitles(
    client, monkeypatch, warning, formats, words
):
    class FakeYoutubeDL:
        def __init__(self, options):
            self.log = options["logger"]

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def extract_info(self, url, download):
            self.log.warning(warning)
            return {"title": "Talk", "formats": formats}

    video_scraper.scrape_video.cache_clear()
    monkeypatch.setattr(video_scraper, "YoutubeDL", FakeYoutubeDL)
    response = summarize(client, "www.youtube.com/watch?v=refused")
    assert words in response.json["error"]


def test_is_video_url():
    assert is_video_url("https://www.youtube.com/watch?v=a")
    assert is_video_url("https://youtu.be/a")
    assert not is_video_url("https://youtube/a")
    assert not is_video_url("https://youtube.com.evil.example/a")
    assert not is_video_url("https://example.com/youtube.com/a")


def test_saved_captions_are_summarized_live(client, monkeypatch, tmp_path):
    captions = "".join(
        f"{i}\n00:00:{i:02d},000 --> 00:00:{i:02d},900\nWe talk about subject {i}.\n\n"
        for i in range(20)
    )
    (tmp_path / "abcdefghijk.json").write_text(
        json.dumps({"title": "Talk", "url": "https://youtu.be/x", "captions": captions})
    )
    monkeypatch.setattr(video_scraper, "SAVED_CAPTIONS", tmp_path)
    monkeypatch.setattr(
        video_scraper, "download_captions", Mock(side_effect=AssertionError)
    )
    video_scraper.scrape_video.cache_clear()
    for algorithm, name in (("lsa", "LSA"), ("tf_idf", "TF-IDF")):
        data = summarize(client, "youtu.be/abcdefghijk", algorithm).json
        assert data["title"] == "Talk"
        assert data["algorithm"] == name
        assert data["summary"]


def test_youtube_id():
    assert (
        youtube_id("https://www.youtube.com/watch?v=abcdefghijk&t=1") == "abcdefghijk"
    )
    assert youtube_id("https://youtu.be/abcdefghijk") == "abcdefghijk"
    assert youtube_id("https://www.youtube.com/watch?v=../../etc/a") is None
    assert youtube_id("https://example.com/watch?v=abcdefghijk") is None
