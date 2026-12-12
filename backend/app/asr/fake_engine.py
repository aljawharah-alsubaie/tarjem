"""A deterministic engine for tests and for running the system without a model.

Tests must be fast and must not download a 500 MB model, so they use this.
It is also handy for frontend work: set ASR_ENGINE=fake.
"""

from __future__ import annotations

from app.asr.base import ProgressCallback, TranscriptionResult
from app.text.chunking import TimedText

DEFAULT_SEGMENTS = [
    TimedText(0.0, 4.0, "السلام عليكم ومرحبا بكم في اجتماع الفريق."),
    TimedText(4.0, 9.5, "اليوم بنناقش موعد تسليم المشروع وخطة الاختبارات."),
    TimedText(9.5, 15.0, "اتفقنا إن موعد التسليم يكون نهاية الشهر."),
    TimedText(15.0, 21.0, "ريم مسؤولة عن الواجهة الأمامية ومشاعل مسؤولة عن قاعدة البيانات."),
    TimedText(21.0, 26.0, "الاجتماع الجاي يوم الأحد الساعة عشرة الصباح."),
]


class FakeEngine:
    name = "fake"

    def __init__(self, segments: list[TimedText] | None = None) -> None:
        self.segments = segments if segments is not None else DEFAULT_SEGMENTS

    def transcribe(
        self,
        audio_path: str,
        language: str = "ar",
        on_progress: ProgressCallback | None = None,
    ) -> TranscriptionResult:
        duration = self.segments[-1].end if self.segments else 0.0
        for segment in self.segments:
            if on_progress and duration:
                on_progress(segment.end / duration)
        return TranscriptionResult(
            segments=list(self.segments),
            language=language,
            duration_seconds=duration,
            model_name=self.name,
            processing_seconds=0.01,
        )
