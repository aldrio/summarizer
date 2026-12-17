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

The tests never call OpenAI or any website.

```properties
poetry run python build.py
poetry run pytest
```

## Limits

The API is public and can spend money, so it has limits. They are set in
[src/limits.py](src/limits.py):

- 10 summaries a minute and 100 a day for each visitor
- 200 LLM summaries a day for everyone together (change it with `LLM_DAILY_LIMIT`)
- 60,000 characters of text for each summary

The counts are kept in memory, so they start again from zero whenever the
server restarts. Set a monthly spending limit in the OpenAI account too.
