import os

import pytest

os.environ["NLTK_DATA"] = "./nltk_data"

from src import article, limits, server, video


@pytest.fixture(autouse=True)
def fresh_state():
    """Give every test empty caches and counters"""
    article.summarize_article.cache_clear()
    article.fetch_page.cache_clear()
    video.summarize_video.cache_clear()
    for limiter in (
        limits.client_per_minute,
        limits.client_per_day,
    ):
        limiter.hits.clear()


@pytest.fixture
def client():
    return server.application.test_client()
