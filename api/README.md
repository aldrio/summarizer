# Summarizer API

This is the API for summarizer.

## Setup

```properties
cp .env.example .env.local
poetry install
```

## Running

```properties
poetry run flask --debug run
```

## Testing

The tests never contact any website.

```properties
poetry run python build.py
poetry run pytest
```

## Saved captions

YouTube often blocks our server, so the captions of the YouTube samples on the
home page are saved in `saved_captions`. Summaries are still made live. To
update the captions, run this on your own computer and commit the result:

```properties
uv run --no-project --with yt-dlp python save_captions.py
```

## Limits

The API is public and runs on a small server, so it has limits. They are set in
[src/limits.py](src/limits.py):

- 10 summaries a minute and 100 a day for each visitor
- 60,000 characters of text for each summary

The counts are kept in memory, so they start again from zero whenever the
server restarts.
