"""BM25 search over transcript chunks.

BM25 is a classic ranking formula used by search engines. For each word of
the question it rewards chunks that contain the word, more so when the word
is rare across chunks (IDF), with diminishing returns for repeated words
(k1) and a correction for chunk length (b).

Why BM25 and not embeddings (yet)? See docs/decisions/006-retrieval-bm25.md:
it needs no model, no GPU and no paid API, works on normalized Arabic, and
gives a measurable baseline. Embeddings can be added later and compared on
the same golden set.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from app.text.arabic import tokenize

# Very common words that carry no meaning for search (after normalization).
ARABIC_STOPWORDS = {
    "في", "من", "علي", "الي", "عن", "مع", "هذا", "هذه", "ذلك", "تلك", "التي", "الذي",
    "هو", "هي", "هم", "انا", "انت", "نحن", "كان", "كانت", "يكون", "ان", "او", "ثم",
    "قد", "لقد", "ما", "ماذا", "لماذا", "كيف", "متي", "اين", "هل", "لا", "لم", "لن",
    "كل", "بعض", "وش", "ايش", "اللي", "يعني", "عشان", "زي", "كذا", "و", "يا", "قال", "قالوا",
}  # fmt: skip

ENGLISH_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "of", "to", "in", "on", "at", "for", "with", "by",
    "from", "about", "is", "are", "was", "were", "be", "been", "it", "this", "that", "these",
    "those", "i", "you", "he", "she", "we", "they", "what", "which", "who", "whom", "when",
    "where", "why", "how", "do", "does", "did", "can", "could", "should", "would", "will",
    "there", "their", "his", "her", "our", "your", "my", "me", "us", "them", "said", "say",
}  # fmt: skip

STOPWORDS = ARABIC_STOPWORDS | ENGLISH_STOPWORDS


# Prefixes glued to Arabic words: "and the", "with the", "for the", "the", "and"...
# Longest first, so "وال" is tried before "و".
_PREFIXES = ("وال", "بال", "فال", "كال", "لل", "ال", "و")


def light_stem(token: str) -> str:
    """Remove one common Arabic prefix (or English plural "s"), keeping 3+ letters."""
    if token.isascii():
        return (
            token[:-1]
            if len(token) > 4 and token.endswith("s") and not token.endswith("ss")
            else token
        )
    for prefix in _PREFIXES:
        if token.startswith(prefix) and len(token) - len(prefix) >= 3:
            return token[len(prefix) :]
    return token


def search_terms(text: str) -> list[str]:
    """Normalized words without stopwords, plus their prefix-free form.

    "للاختبارات" and "الاختبارات" both also produce "اختبارات", so a question
    and a transcript that use different prefixes still match.
    """
    terms = []
    for token in tokenize(text):
        if token in STOPWORDS:
            continue
        terms.append(token)
        stem = light_stem(token)
        if stem != token:
            terms.append(stem)
    return terms


@dataclass(frozen=True)
class SearchHit:
    index: int
    score: float


class BM25Index:
    def __init__(self, documents: list[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.docs = [Counter(search_terms(doc)) for doc in documents]
        self.lengths = [sum(doc.values()) for doc in self.docs]
        self.avg_length = (sum(self.lengths) / len(self.lengths)) if self.lengths else 0.0
        document_frequency: Counter[str] = Counter()
        for doc in self.docs:
            document_frequency.update(doc.keys())
        n = len(self.docs)
        self.idf = {
            term: math.log(1 + (n - freq + 0.5) / (freq + 0.5))
            for term, freq in document_frequency.items()
        }

    def score(self, query_terms: list[str], doc_index: int) -> float:
        doc = self.docs[doc_index]
        length = self.lengths[doc_index]
        score = 0.0
        for term in query_terms:
            frequency = doc.get(term, 0)
            if not frequency:
                continue
            norm = 1 - self.b + self.b * (length / self.avg_length if self.avg_length else 0)
            score += (
                self.idf.get(term, 0.0) * (frequency * (self.k1 + 1)) / (frequency + self.k1 * norm)
            )
        return score

    def search(self, query: str, top_k: int = 4) -> list[SearchHit]:
        terms = search_terms(query)
        if not terms or not self.docs:
            return []
        hits = [SearchHit(i, self.score(terms, i)) for i in range(len(self.docs))]
        hits = [hit for hit in hits if hit.score > 0]
        hits.sort(key=lambda hit: hit.score, reverse=True)
        return hits[:top_k]
