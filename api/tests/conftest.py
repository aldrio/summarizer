import os

import pytest

os.environ["OPENAI_API_KEY"] = "test-key"
os.environ["NLTK_DATA"] = "./nltk_data"

from src import article, limits, server, video


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch):
    """Give every test empty caches and counters, and no way to spend money"""
    article.summarize_article.cache_clear()
    article.fetch_page.cache_clear()
    video.summarize_video.cache_clear()
    for limiter in (
        limits.client_per_minute,
        limits.client_per_day,
        limits.llm_per_day,
    ):
        limiter.hits.clear()

    def no_network(*_args, **_kwargs):
        raise AssertionError("tests must not call OpenAI")

    monkeypatch.setattr(server.SUMMARIZERS["llm"], "client", no_network)


@pytest.fixture
def client():
    return server.application.test_client()
