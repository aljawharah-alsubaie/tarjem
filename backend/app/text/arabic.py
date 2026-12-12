"""Arabic text normalization.

Speech-recognition output and human transcripts often differ only in
spelling conventions (hamza forms, taa marbuta, diacritics, punctuation).
We normalize both sides before comparing them, so the error rate reflects
real recognition mistakes instead of spelling style.

This module is used in three places:
- evaluation (WER/CER on SADA),
- search (BM25 retrieval for question answering),
- tests.
"""

from __future__ import annotations

import re
import unicodedata

# Tashkeel (harakat), tanween, shadda, sukun, superscript alef, Quranic marks.
_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭ]")
_TATWEEL = "ـ"

_CHAR_MAP = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ة": "ه",
        "ى": "ي",
        "ؤ": "و",
        "ئ": "ي",
        # Eastern Arabic-Indic digits -> ASCII digits
        "٠": "0",
        "١": "1",
        "٢": "2",
        "٣": "3",
        "٤": "4",
        "٥": "5",
        "٦": "6",
        "٧": "7",
        "٨": "8",
        "٩": "9",
    }
)

# Anything that is not a letter, a digit or whitespace becomes a space.
_PUNCTUATION = re.compile(r"[^\w\s]", flags=re.UNICODE)
_UNDERSCORE = re.compile(r"_+")
_SPACES = re.compile(r"\s+")


def remove_diacritics(text: str) -> str:
    """Remove harakat and tatweel, keep the letters."""
    return _DIACRITICS.sub("", text).replace(_TATWEEL, "")


def normalize_arabic(text: str) -> str:
    """Return a canonical form of Arabic text for comparison and search.

    Steps (order matters):
    1. Unicode NFKC (unifies presentation forms such as ligatures).
    2. Remove diacritics and tatweel.
    3. Unify letter variants (alef forms, taa marbuta, alef maqsura, hamza seats).
    4. Replace punctuation with spaces.
    5. Lowercase Latin letters and collapse whitespace.
    """
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = remove_diacritics(text)
    text = text.translate(_CHAR_MAP)
    text = _PUNCTUATION.sub(" ", text)
    text = _UNDERSCORE.sub(" ", text)
    text = text.lower()
    return _SPACES.sub(" ", text).strip()


def tokenize(text: str) -> list[str]:
    """Normalize, then split into words."""
    normalized = normalize_arabic(text)
    return normalized.split() if normalized else []
