"""The contract every speech-recognition engine must follow.

The rest of the system depends on this interface, not on Whisper itself.
That lets us swap engines (a bigger model, a hosted API, a fake engine
for tests) without touching the worker or the API.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from app.text.chunking import TimedText

ProgressCallback = Callable[[float], None]
"""Called with a value between 0.0 and 1.0 while transcription runs."""


@dataclass
class TranscriptionResult:
    segments: list[TimedText]
    language: str
    duration_seconds: float
    model_name: str
    processing_seconds: float = 0.0
    extra: dict[str, object] = field(default_factory=dict)

    @property
    def text(self) -> str:
        return " ".join(s.text.strip() for s in self.segments).strip()

    @property
    def real_time_factor(self) -> float:
        """Processing time divided by audio length. Below 1.0 = faster than real time."""
        if self.duration_seconds <= 0:
            return 0.0
        return self.processing_seconds / self.duration_seconds


class SpeechEngine(Protocol):
    name: str

    def transcribe(
        self,
        audio_path: str,
        language: str = "ar",
        on_progress: ProgressCallback | None = None,
    ) -> TranscriptionResult:
        """language: "ar", "en", or "auto" to detect it. The result reports the language used."""
        ...
