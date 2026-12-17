from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from src import article, limits, server, video
from src.scraping.safe_fetch import BadStatusError, FetchTimeoutError
from src.scraping.video import NoSubtitlesError, is_video_url, vtt_to_srt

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


def fake_llm(monkeypatch, text):
    create = Mock(
        return_value=SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=text))]
        )
    )
    monkeypatch.setattr(
        server.SUMMARIZERS["llm"],
        "client",
        SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create))
        ),
    )
    return create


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


def test_llm_article_is_cached(client, monkeypatch):
    serve(monkeypatch)
    create = fake_llm(monkeypatch, "It cost $3.5 million.\n\nCats won.")
    for _ in range(2):
        data = summarize(client, algorithm="llm").json
        assert data["summary"] == [["It cost $3.5 million."], ["Cats won."]]
    assert create.call_count == 1


def test_llm_input_is_capped(client, monkeypatch):
    serve(monkeypatch, b"<p>" + b"A short sentence here. " * 10_000 + b"</p>")
    create = fake_llm(monkeypatch, "Short.")
    assert summarize(client, algorithm="llm").json["truncated"] is True
    content = create.call_args.kwargs["messages"][1]["content"]
    assert len(content) < limits.MAX_TEXT_LENGTH * 1.1


def test_llm_daily_limit(client, monkeypatch):
    serve(monkeypatch)
    create = fake_llm(monkeypatch, "Short.")
    monkeypatch.setattr(limits, "llm_per_day", limits.RateLimiter(1, 60))
    assert summarize(client, "example.com/1", "llm").status_code == 200
    assert summarize(client, "example.com/2", "llm").status_code == 429
    assert create.call_count == 1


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
        ("youtube", TimeoutError(), "YouTube has since blocked", "youtube_blocked"),
        ("youtube", NoSubtitlesError(), "no English subtitles", None),
        ("youtube", Exception("Video unavailable"), "private or unavailable", None),
        ("dailymotion", Exception("403"), "Couldn't read this video", None),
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


def test_is_video_url():
    assert is_video_url("https://www.youtube.com/watch?v=a")
    assert is_video_url("https://youtu.be/a")
    assert not is_video_url("https://youtube/a")
    assert not is_video_url("https://youtube.com.evil.example/a")
    assert not is_video_url("https://example.com/youtube.com/a")
