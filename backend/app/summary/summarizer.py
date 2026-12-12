"""Summaries of a transcript.

With a language model: map-reduce.
  - Map: summarize each part of a long transcript separately
    (a long transcript does not fit in one request).
  - Reduce: combine the partial summaries into one summary + key points.

Without a language model: an extractive summary. We score each sentence by
how many frequent (non-stopword) words it contains and keep the top ones in
their original order. Crude, but it works offline and never invents facts.
"""

from __future__ import annotations

import json
import logging
import re
from collections import Counter
from dataclasses import dataclass, field

from app.llm.client import ChatModel, LLMError
from app.qa.retriever import search_terms
from app.text.chunking import TimedText
from app.text.language import supported

logger = logging.getLogger(__name__)

# Prompts are written in English (models follow English instructions most
# reliably) and ask for the output in the recording's language.
LANGUAGE_NAMES = {"ar": "Arabic", "en": "English"}

MAP_PROMPT = (
    "Summarize this part of an automatic transcript in 3 to 5 sentences, in {language}. "
    "The transcript may contain recognition mistakes. Do not add information that is not there."
)

REDUCE_PROMPT = """You are given summaries of consecutive parts of one recording.
Write the final summary of the whole recording in {language}.
Return JSON only, with no other text, in this shape:
{{"summary": "a paragraph of 3 to 6 sentences", "points": ["key point", "decision", "action item"]}}
Do not add information that is not in the summaries."""

MAX_WORDS_PER_PART = 1500


@dataclass
class Summary:
    summary: str
    points: list[str] = field(default_factory=list)
    produced_by: str = "extractive"


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!؟?،])\s+|\n+", text)
    return [part.strip() for part in parts if len(part.split()) >= 3]


def extractive_summary(
    text: str, max_sentences: int = 4, segments: list[TimedText] | None = None
) -> Summary:
    sentences = split_sentences(text)
    # Speech engines often return Arabic without punctuation, so the text is one
    # long "sentence". The engine's own segments are better sentence units then.
    if len(sentences) <= 1 and segments:
        sentences = [s.text.strip() for s in segments if len(s.text.split()) >= 3]
    if not sentences:
        return Summary(summary=text.strip()[:500], points=[], produced_by="extractive")
    frequencies = Counter(term for sentence in sentences for term in search_terms(sentence))
    if not frequencies:
        return Summary(summary=" ".join(sentences[:max_sentences]), produced_by="extractive")

    def score(sentence: str) -> float:
        terms = search_terms(sentence)
        return sum(frequencies[t] for t in terms) / (len(terms) or 1)

    ranked = sorted(range(len(sentences)), key=lambda i: score(sentences[i]), reverse=True)
    keep = sorted(ranked[:max_sentences])
    chosen = [sentences[i] for i in keep]
    return Summary(summary=" ".join(chosen), points=chosen, produced_by="extractive")


def split_into_parts(segments: list[TimedText], max_words: int = MAX_WORDS_PER_PART) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    count = 0
    for segment in segments:
        words = len(segment.text.split())
        if current and count + words > max_words:
            parts.append(" ".join(current))
            current, count = [], 0
        current.append(segment.text.strip())
        count += words
    if current:
        parts.append(" ".join(current))
    return parts


def parse_reduce_output(raw: str) -> tuple[str, list[str]]:
    # Models sometimes wrap JSON in ```json fences; extract the object.
    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    if not match:
        return raw.strip(), []
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return raw.strip(), []
    summary = str(data.get("summary", "")).strip()
    points = [str(p).strip() for p in data.get("points", []) if str(p).strip()]
    return summary or raw.strip(), points


def summarize(
    segments: list[TimedText], chat_model: ChatModel | None, language: str = "ar"
) -> Summary:
    text = " ".join(s.text.strip() for s in segments).strip()
    if not text:
        return Summary(summary="", points=[], produced_by="empty")
    if chat_model is None:
        return extractive_summary(text, segments=segments)

    try:
        parts = split_into_parts(segments)
        name = LANGUAGE_NAMES.get(supported(language), "Arabic")
        map_prompt = MAP_PROMPT.format(language=name)
        reduce_prompt = REDUCE_PROMPT.format(language=name)
        partials = [chat_model.complete(map_prompt, part, max_tokens=400) for part in parts]
        raw = chat_model.complete(reduce_prompt, "\n\n".join(partials), max_tokens=900)
    except LLMError:
        logger.exception("llm failed, falling back to extractive summary")
        result = extractive_summary(text, segments=segments)
        result.produced_by = "extractive-fallback"
        return result

    summary, points = parse_reduce_output(raw)
    return Summary(summary=summary, points=points, produced_by=chat_model.name)
