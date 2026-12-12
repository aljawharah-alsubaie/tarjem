"""Answer a question about one recording (retrieval-augmented generation).

1. Retrieve: find the chunks most related to the question (BM25).
2. Generate: give only those chunks to the language model, numbered and
   timestamped, and instruct it to answer from them alone and cite them.
3. Ground: return the answer together with the exact time ranges used,
   so the user can click and listen to verify.

Without a configured language model we still return the best matching
passages (an "extractive" answer). The system keeps working; it is just
less fluent.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from app.llm.client import ChatModel, LLMError
from app.qa.retriever import BM25Index
from app.text.chunking import TimedText

logger = logging.getLogger(__name__)

NOT_FOUND = "ما لقيت إجابة لهذا السؤال في التسجيل."

SYSTEM_PROMPT = f"""أنت مساعد يجاوب عن أسئلة حول تسجيل صوتي تم تفريغه نصياً.
القواعد:
- جاوب فقط من المقاطع المعطاة لك. لا تستخدم معلومات من خارجها.
- إذا الإجابة غير موجودة في المقاطع، اكتب بالضبط: {NOT_FOUND}
- اذكر رقم المقطع اللي اعتمدت عليه بين قوسين مربعين، مثل [2].
- جاوب بنفس لغة السؤال، وباختصار ووضوح.
- التفريغ آلي وقد يحتوي أخطاء إملائية؛ افهم المقصود من السياق."""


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


def format_time(seconds: float) -> str:
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


def build_prompt(question: str, sources: list[Source]) -> str:
    lines = ["المقاطع:"]
    for number, source in enumerate(sources, start=1):
        lines.append(
            f"[{number}] ({format_time(source.start)} - {format_time(source.end)}) {source.text}"
        )
    lines.append("")
    lines.append(f"السؤال: {question}")
    return "\n".join(lines)


def cited_numbers(answer: str) -> list[int]:
    return [int(n) for n in re.findall(r"\[(\d+)\]", answer)]


def answer_question(
    question: str,
    chunks: list[TimedText],
    chat_model: ChatModel | None,
    top_k: int = 4,
) -> Answer:
    index = BM25Index([chunk.text for chunk in chunks])
    hits = index.search(question, top_k=top_k)
    sources = [
        Source(chunks[hit.index].start, chunks[hit.index].end, chunks[hit.index].text, hit.score)
        for hit in hits
    ]

    if not sources:
        return Answer(answer=NOT_FOUND, sources=[], answered_by="retrieval")

    if chat_model is None:
        best = sources[0]
        return Answer(
            answer=f"أقرب مقطع للسؤال ({format_time(best.start)}): {best.text}",
            sources=sources,
            answered_by="extractive",
        )

    try:
        text = chat_model.complete(SYSTEM_PROMPT, build_prompt(question, sources))
    except LLMError:
        logger.exception("llm failed, falling back to extractive answer")
        best = sources[0]
        return Answer(
            answer=f"أقرب مقطع للسؤال ({format_time(best.start)}): {best.text}",
            sources=sources,
            answered_by="extractive-fallback",
        )

    if NOT_FOUND in text:
        return Answer(answer=NOT_FOUND, sources=[], answered_by=chat_model.name)

    # Keep the sources the model actually cited first; fall back to retrieval order.
    cited = [n for n in cited_numbers(text) if 1 <= n <= len(sources)]
    if cited:
        ordered = [sources[n - 1] for n in dict.fromkeys(cited)]
        sources = ordered + [s for s in sources if s not in ordered]

    return Answer(answer=text, sources=sources, answered_by=chat_model.name)
