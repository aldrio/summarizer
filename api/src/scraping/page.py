from functools import lru_cache
import os
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from .safe_fetch import FetchError, safe_get

WEBAPP_URL = os.environ.get("WEBAPP_URL")

# Say honestly who we are, with an address site owners can look up
USER_AGENT = "SummarizerBot/1.0" + (f" (+{WEBAPP_URL})" if WEBAPP_URL else "")


class NotAnArticleError(FetchError):
    """The address leads to something other than a web page"""


@lru_cache(maxsize=16)
def fetch_page(url):
    """
    Fetches a web page.
    Returns its HTML, its character set if known, and its final address.
    """
    body, content_type, final_url = safe_get(
        url,
        {
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en",
            "Accept-Encoding": "gzip, deflate",
        },
    )
    if not content_type.lower().startswith(("text/html", "application/xhtml+xml")):
        raise NotAnArticleError("bad content-type")

    charset = re.search(r"charset=[\"']?([\w-]+)", content_type, re.IGNORECASE)
    return body, charset.group(1) if charset else None, final_url


def parse_page(body, charset):
    return BeautifulSoup(body, "html.parser", from_encoding=charset)


def web_url(url, base):
    """Make a link absolute. Returns None unless it is an http(s) address."""
    if not url:
        return None
    try:
        absolute = urljoin(base, url.strip())
        return absolute if urlsplit(absolute).scheme in ("http", "https") else None
    except ValueError:
        return None


def get_page_title(page):
    """
    Gets the title of the page from the BeautifulSoup page
    """
    og_title = page.find(name="meta", property="og:title")
    if og_title is not None:
        return og_title.get("content")

    tw_title = page.find(name="meta", property="twitter:title")
    if tw_title is not None:
        return tw_title.get("content")

    h1_title = page.find(name="h1")
    if h1_title is not None:
        return h1_title.get_text()

    title = page.find("title")
    if title is not None:
        return title.get_text()

    return None


def get_image(page):
    """
    Gets the preview image from the BeautifulSoup page
    """
    og_image = page.find(name="meta", property="og:image")
    if og_image is not None:
        return og_image.get("content")

    tw_image = page.find(name="meta", property="twitter:image")
    if tw_image is not None:
        return tw_image.get("content")

    return None


def get_icon(page, url):
    """
    Gets the address of the site's icon from the BeautifulSoup page
    """
    for link in page.find_all("link", rel="icon"):
        icon = web_url(link.get("href"), url)
        if icon:
            return icon

    return default_icon(url)


def default_icon(url):
    return urljoin(url, "/favicon.ico")
