"""
Saves the captions of the YouTube samples on the home page, because YouTube
often blocks our server. The summaries are still made live from these captions.

Run this on your own computer, then commit the saved_captions folder.
"""

import json

from src.scraping.video import SAVED_CAPTIONS, download_captions, youtube_id

SAMPLES = [
    "https://www.youtube.com/watch?v=arj7oStGLkU",
    "https://www.youtube.com/watch?v=0lbFEMqO_gg",
]

if __name__ == "__main__":
    SAVED_CAPTIONS.mkdir(exist_ok=True)
    for sample in SAMPLES:
        title, url, captions = download_captions(sample)
        path = SAVED_CAPTIONS / f"{youtube_id(sample)}.json"
        path.write_text(
            json.dumps(
                {"title": title, "url": url, "captions": captions},
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf8",
        )
        print(f"Saved {title}")
