"""Language helpers for a bilingual (Arabic / English) system.

The recording, the question and the user interface can each be Arabic or
English. Answers and fallbacks should follow the language of the question,
summaries the language of the recording.
"""

from __future__ import annotations

import re

SUPPORTED_LANGUAGES = ("ar", "en")

_ARABIC = re.compile(r"[؀-ۿݐ-ݿ]")
_LATIN = re.compile(r"[A-Za-z]")


def detect_language(text: str, default: str = "ar") -> str:
    """Pick "ar" or "en" by counting letters of each script."""
    arabic = len(_ARABIC.findall(text or ""))
    latin = len(_LATIN.findall(text or ""))
    if arabic == 0 and latin == 0:
        return default
    return "ar" if arabic >= latin else "en"


def supported(language: str | None, default: str = "ar") -> str:
    """Map any language code to one we have messages and prompts for."""
    return language if language in SUPPORTED_LANGUAGES else default


MESSAGES: dict[str, dict[str, str]] = {
    "not_found": {
        "ar": "ما لقيت إجابة لهذا السؤال في التسجيل.",
        "en": "I couldn't find an answer to this question in the recording.",
    },
    "closest_passage": {
        "ar": "أقرب مقطع للسؤال ({time}): {text}",
        "en": "Closest passage ({time}): {text}",
    },
}


def message(key: str, language: str, **values: str) -> str:
    return MESSAGES[key][supported(language)].format(**values)
