import logging
import re

import nltk
import openai

from ..errors import PublicError
from ..limits import check_llm_budget
from .summarizer import Summarizer

MODEL = "gpt-6-luna"
MAX_OUTPUT_TOKENS = 1000
TIMEOUT_SECONDS = 60


class GptSummarizer(Summarizer):

    def __init__(self, model=MODEL):
        self.model = model
        self.client = None

    def complete(self, instructions: str, content: str) -> str:
        """Ask the model once, within the daily budget"""
        if self.client is None:
            # Created on first use so the API still runs without a key
            try:
                self.client = openai.OpenAI(timeout=TIMEOUT_SECONDS, max_retries=1)
            except openai.OpenAIError as e:
                raise PublicError(
                    "LLM summaries aren't set up. Choose LSA or TF-IDF on the home page.",
                    e,
                    status=503,
                ) from e

        check_llm_budget()
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": instructions},
                    {"role": "user", "content": content},
                ],
                # Our version of the openai package is older than these settings
                extra_body={
                    "max_completion_tokens": MAX_OUTPUT_TOKENS,
                    "reasoning_effort": "none",
                },
            )
        except openai.OpenAIError as e:
            logging.exception("OpenAI request failed")
            raise PublicError(
                "The LLM couldn't write a summary right now. Try again later, "
                "or choose LSA or TF-IDF on the home page.",
                e,
                status=502,
            ) from e
        return response.choices[0].message.content or ""

    def summarize_article(self, paragraphs):
        """Summarize content with an LLM"""

        content = "\n\n".join([" ".join(s) for s in paragraphs])
        text = self.complete(
            "You are an abstractive summarizer assistant. Summarize the user supplied text into 2 paragraphs so it can be read and understood quickly and easily. Try to maintain the voice of the original author.",
            content,
        )
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        return [nltk.tokenize.sent_tokenize(p) for p in paragraphs]

    def summarize_video(self, subs):
        """Summarize content with an LLM"""

        content = "\n".join([f"{i}: {sub}" for i, sub in enumerate(subs)])

        text = self.complete(
            "You are an extractive summarizer assistant. First, create a summary in your own words to prepare youself. Then, create an extractive summary of the video using direct, unmodified, quotes. Condense the subtitles by removing captions that are irrelevant or redundant. Within your extractive summary write a comma separated list of the caption line indices needed to reconstruct your summary. Cite each quote with the caption index in parenthesis at the end of each line. Example: (1). For quotes that span multiple caption indices, write them in a comma separated list: (3,4,5). Make sure you cite every caption line the quote is from, even if it is a single word. Try to keep your final summary under 2 parapgraphs.",
            f"=== Start of video ===\n\n{content}\n\n=== End of video ===",
        )

        # find all the cited indices
        indices = re.findall(r"\((\d+(?:,\s*\d+)*)\)", text)
        indices = [int(i.strip()) for r in indices for i in r.split(",")]
        indices = sorted(list(set(indices)))

        extracted_subs = [subs[i] for i in indices if i < len(subs) and i >= 0]
        return extracted_subs

    def algorithm_name(self):
        return "LLM"

    def supports_malformed(self):
        return True
