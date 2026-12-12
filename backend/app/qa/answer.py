"""Answer a question about one recording (retrieval-augmented generation).

1. Retrieve: find the chunks most related to the question (BM25).
2. Generate: give only those chunks to the language model, numbered and
   timestamped, and instruct it to answer from them alone and cite them.
3. Ground: return the answer together with the exact time ranges used,
   so the user can play that part of the recording and verify.

Answers follow the language of the question (Arabic or English), whatever
the language of the recording.

Without a configured language model we still return the best matching
passage (an "extractive" answer). The system keeps working; it is just
less fluent.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from app.llm.client import ChatModel, LLMError
from app.qa.retriever import BM25Index
from app.text.chunking import TimedText
from app.text.language import detect_language, message

logger = logging.getLogger(__name__)

# The model writes this exact token when the passages do not contain the answer.
# We then replace it with a message in the user's language. A fixed token is
# easier to detect reliably than a sentence the model might rephrase.
NOT_FOUND_TOKEN = "NOT_FOUND"  # noqa: S105 (not a password)

SYSTEM_PROMPT = f"""You answer questions about an automatically transcribed audio recording.
Rules:
- Use ONLY the numbered passages you are given. Never use outside knowledge.
- If the passages do not contain the answer, reply with exactly: {NOT_FOUND_TOKEN}
- Cite the passage numbers you used in square brackets, for example [2].
- Answer in the same language as the question (Arabic or English), briefly and clearly.
- The transcript is automatic and may contain spelling mistakes; infer the intended words."""


@dataclass
class Source:
    start: float
    end: float
    text: str
    score: float

    def as_dict(self) -> dict:
        return {
            "start": self.start,
            "end": self.end,
            "text": self.text,
            "score": round(self.score, 4),
        }


@dataclass
class Answer:
    answer: str
    sources: list[Source] = field(default_factory=list)
    answered_by: str = "extractive"
    language: str = "ar"

    @property
    def found(self) -> bool:
        return bool(self.sources)


def format_time(seconds: float) -> str:
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


def build_prompt(question: str, sources: list[Source]) -> str:
    lines = ["Passages:"]
    for number, source in enumerate(sources, start=1):
        lines.append(
            f"[{number}] ({format_time(source.start)} - {format_time(source.end)}) {source.text}"
        )
    lines.append("")
    lines.append(f"Question: {question}")
    return "\n".join(lines)


def cited_numbers(answer: str) -> list[int]:
    return [int(n) for n in re.findall(r"\[(\d+)\]", answer)]


def best_sentence(question: str, chunk: Source, segments: list[TimedText] | None) -> Source | None:
    """Inside the best chunk, find the single sentence closest to the question.

    A chunk can be a minute long; the answer is usually one sentence of it.
    Returning that sentence (with its own start/end) gives a short answer and
    lets the user play just those seconds.
    """
    if not segments:
        return None
    inside = [
        s for s in segments if s.start >= chunk.start and s.end <= chunk.end and s.text.strip()
    ]
    if len(inside) < 2:
        return None
    hits = BM25Index([s.text for s in inside]).search(question, top_k=1)
    if not hits:
        return None
    position = hits[0].index
    picked = [inside[position]]
    # A very short sentence ("ويطلع لي ملخص") reads better with the next one.
    if len(picked[0].text.split()) < 4 and position + 1 < len(inside):
        picked.append(inside[position + 1])
    return Source(
        start=picked[0].start,
        end=picked[-1].end,
        text=" ".join(s.text.strip() for s in picked),
        score=hits[0].score,
    )


def _extractive(
    question: str,
    sources: list[Source],
    segments: list[TimedText] | None,
    language: str,
    answered_by: str,
) -> Answer:
    sentence = best_sentence(question, sources[0], segments)
    best = sentence or sources[0]
    text = message("closest_passage", language, time=format_time(best.start), text=best.text)
    ordered = [sentence, *sources] if sentence else sources
    return Answer(answer=text, sources=ordered, answered_by=answered_by, language=language)


def answer_question(
    question: str,
    chunks: list[TimedText],
    chat_model: ChatModel | None,
    top_k: int = 4,
    segments: list[TimedText] | None = None,
) -> Answer:
    """chunks: searchable passages; segments: the original sentences (optional),
    used to narrow an extractive answer down to one sentence."""
    language = detect_language(question)
    index = BM25Index([chunk.text for chunk in chunks])
    hits = index.search(question, top_k=top_k)
    sources = [
        Source(chunks[hit.index].start, chunks[hit.index].end, chunks[hit.index].text, hit.score)
        for hit in hits
    ]

    if not sources:
        return Answer(message("not_found", language), [], "retrieval", language)

    if chat_model is None:
        return _extractive(question, sources, segments, language, "extractive")

    try:
        text = chat_model.complete(SYSTEM_PROMPT, build_prompt(question, sources))
    except LLMError:
        logger.exception("llm failed, falling back to extractive answer")
        return _extractive(question, sources, segments, language, "extractive-fallback")

    if NOT_FOUND_TOKEN in text:
        return Answer(message("not_found", language), [], chat_model.name, language)

    # Keep the sources the model actually cited first; fall back to retrieval order.
    cited = [n for n in cited_numbers(text) if 1 <= n <= len(sources)]
    if cited:
        ordered = [sources[n - 1] for n in dict.fromkeys(cited)]
        sources = ordered + [s for s in sources if s not in ordered]

    return Answer(answer=text, sources=sources, answered_by=chat_model.name, language=language)
