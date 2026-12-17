from functools import lru_cache
import re
import nltk

from .errors import PublicError
from .summarizers.summarizer import Summarizer
from .limits import truncate_paragraphs
from .scraping.page import (
    NotAnArticleError,
    fetch_page,
    get_icon,
    get_image,
    get_page_title,
    parse_page,
    web_url,
)
from .scraping.safe_fetch import (
    BadStatusError,
    BlockedAddressError,
    FetchTimeoutError,
    TooLargeError,
)


def describe_fetch_error(error: Exception) -> PublicError:
    """Explain to the user why a page could not be downloaded"""
    if isinstance(error, BlockedAddressError):
        return PublicError("That address isn't a public website.", error, status=400)
    if isinstance(error, NotAnArticleError):
        return PublicError("That link isn't a web page.", error, status=422)
    if isinstance(error, TooLargeError):
        return PublicError("That page is too large to summarize.", error, status=422)
    if isinstance(error, FetchTimeoutError):
        return PublicError("The site took too long to respond.", error, status=504)
    if isinstance(error, BadStatusError):
        if error.status in (401, 402, 403, 451):
            return PublicError(
                "This site doesn't let automated tools read its pages, "
                "so it can't be summarized here.",
                error,
                status=422,
            )
        if error.status in (404, 410):
            return PublicError("That page doesn't exist.", error, status=422)
        if error.status == 429:
            return PublicError(
                "The site is limiting our requests. Please try again later.",
                error,
                status=502,
            )
        return PublicError(
            f"The site answered with an error ({error.status}).", error, status=502
        )
    return PublicError(
        "Couldn't reach that site. Please check the link.", error, status=502
    )


@lru_cache(maxsize=128)
def summarize_article(url, summarizer: Summarizer):
    try:
        html, charset, final_url = fetch_page(url)
    except Exception as e:
        raise describe_fetch_error(e) from e

    page = parse_page(html, charset)
    title = get_page_title(page)
    image = web_url(get_image(page), final_url)
    icon = get_icon(page, final_url)

    # Parse body of page
    page = page.find("body") or page

    # remove scripts and styles
    for script in page(["script", "style"]):
        script.decompose()

    # Find content
    content = page.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "h7", "p"])

    paragraphs = []
    for content in content:
        text = content.get_text()
        # collapse white space
        text = re.sub(r"\s+", " ", text)
        text = text.strip()

        if not text:
            continue
        # Split into sentences
        sentences = nltk.tokenize.sent_tokenize(text)
        paragraphs.append(sentences)

    if not paragraphs:
        raise PublicError(
            "Couldn't find any text to summarize on that page.", status=422
        )
    paragraphs, truncated = truncate_paragraphs(paragraphs)

    # Summarize
    summarized_paragraphs = summarizer.summarize_article(paragraphs)

    # Calculate reduction ratio
    full_content = [sentence for paragraph in paragraphs for sentence in paragraph]
    full_content_len = sum(len(sentence) for sentence in full_content)

    summarized_content = [
        sentence for paragraph in summarized_paragraphs for sentence in paragraph
    ]
    summarized_content_len = sum(len(sentence) for sentence in summarized_content)

    if summarized_content_len == 0:
        raise PublicError(
            "There isn't enough text on that page to summarize.", status=422
        )

    return {
        "title": title or final_url,
        "summary": summarized_paragraphs,
        "image": image,
        "icon": icon,
        "truncated": truncated,
        "reductionRatio": full_content_len / summarized_content_len - 1.0,
    }
