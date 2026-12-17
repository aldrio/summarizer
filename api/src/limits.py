"""
Limits that keep a public, money-spending endpoint under control.

Counters live in memory. That is enough because the API runs as one process
(see startCommand in render.yaml), but they reset whenever it restarts. The
spending limit set in the OpenAI account is the real backstop.
"""

import os
import threading
import time
from collections import deque

from .errors import PublicError

MAX_URL_LENGTH = 2048

# Longest text we summarize. About 15k tokens, or an hour of speech.
# More than this takes the small Render instance too long.
MAX_TEXT_LENGTH = 60_000

# Summarizing is CPU heavy and the Render instance is small
MAX_CONCURRENT_SUMMARIES = 2


class RateLimiter:
    """Allows `limit` hits per key in any `window` seconds"""

    def __init__(self, limit: int, window: float):
        self.limit = limit
        self.window = window
        self.hits: dict[str, deque[float]] = {}
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self.lock:
            # Forget idle keys so the dictionary can't grow forever
            if len(self.hits) > 10_000:
                self.hits = {
                    k: h for k, h in self.hits.items() if h[-1] > now - self.window
                }

            hits = self.hits.setdefault(key, deque())
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True


client_per_minute = RateLimiter(10, 60)
client_per_day = RateLimiter(100, 24 * 60 * 60)
llm_per_day = RateLimiter(int(os.environ.get("LLM_DAILY_LIMIT", "200")), 24 * 60 * 60)
summary_slots = threading.BoundedSemaphore(MAX_CONCURRENT_SUMMARIES)


def client_address(request) -> str:
    """
    The visitor's IP address.

    Render's traffic arrives through Cloudflare, which sets CF-Connecting-IP
    itself. X-Forwarded-For is not used because visitors can put anything in it.
    """
    if os.environ.get("RENDER"):
        address = request.headers.get("CF-Connecting-IP")
        if address:
            return address
    return request.remote_addr or "unknown"


def check_client_limits(request):
    address = client_address(request)
    if not client_per_minute.allow(address):
        raise PublicError(
            "You're summarizing too quickly. Please wait a minute and try again.",
            status=429,
        )
    if not client_per_day.allow(address):
        raise PublicError(
            "You've reached today's limit. Please come back tomorrow.", status=429
        )


def check_llm_budget():
    """Call right before spending money, so cached summaries stay free"""
    if not llm_per_day.allow("llm"):
        raise PublicError(
            "The site has reached its daily limit for LLM summaries. "
            "Choose LSA or TF-IDF on the home page, or try again tomorrow.",
            status=429,
        )


def truncate_paragraphs(paragraphs: list[list[str]]) -> tuple[list[list[str]], bool]:
    """
    Keep whole sentences from the start until MAX_TEXT_LENGTH is reached.
    Returns the kept paragraphs and whether anything was dropped.
    """
    kept = []
    remaining = MAX_TEXT_LENGTH
    for paragraph in paragraphs:
        kept_sentences = []
        for sentence in paragraph:
            if len(sentence) > remaining:
                if kept_sentences:
                    kept.append(kept_sentences)
                return kept, True
            kept_sentences.append(sentence)
            remaining -= len(sentence)
        kept.append(kept_sentences)
    return kept, False
