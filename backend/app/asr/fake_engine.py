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


ENGLISH_SEGMENTS = [
    TimedText(0.0, 4.0, "Hello everyone and welcome to the team meeting."),
    TimedText(4.0, 9.5, "Today we will discuss the project deadline and the test plan."),
    TimedText(9.5, 15.0, "We agreed that the deadline is the end of the month."),
    TimedText(15.0, 21.0, "Reem owns the frontend and Mashael owns the database."),
    TimedText(21.0, 26.0, "The next meeting is on Sunday at ten in the morning."),
]


class FakeEngine:
    name = "fake"

    def __init__(self, segments: list[TimedText] | None = None) -> None:
        self.custom_segments = segments

    def transcribe(
        self,
        audio_path: str,
        language: str = "ar",
        on_progress: ProgressCallback | None = None,
    ) -> TranscriptionResult:
        if self.custom_segments is not None:
            segments = self.custom_segments
        else:
            # "auto" behaves like Arabic, the project's main language.
            segments = ENGLISH_SEGMENTS if language == "en" else DEFAULT_SEGMENTS
            language = "en" if language == "en" else "ar"
        duration = segments[-1].end if segments else 0.0
        for segment in segments:
            if on_progress and duration:
                on_progress(segment.end / duration)
        return TranscriptionResult(
            segments=list(segments),
            language=language,
            duration_seconds=duration,
            model_name=self.name,
            processing_seconds=0.01,
        )
