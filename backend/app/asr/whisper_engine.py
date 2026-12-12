"""Speech engine backed by faster-whisper.

The model is loaded lazily (on first use) and reused, because loading takes
seconds and hundreds of megabytes. In the worker process one engine instance
serves every job.
"""

from __future__ import annotations

import logging
import threading
import time

from app.asr.base import ProgressCallback, TranscriptionResult
from app.text.chunking import TimedText

logger = logging.getLogger(__name__)


class WhisperEngine:
    def __init__(
        self,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        beam_size: int = 5,
        vad_filter: bool = True,
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.beam_size = beam_size
        self.vad_filter = vad_filter
        self.name = f"faster-whisper-{model_size}"
        self._model = None
        self._lock = threading.Lock()

    def _load(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    # Imported here so the API can run without the heavy ASR packages.
                    from faster_whisper import WhisperModel

                    logger.info(
                        "loading speech model",
                        extra={"model": self.model_size, "device": self.device},
                    )
                    self._model = WhisperModel(
                        self.model_size, device=self.device, compute_type=self.compute_type
                    )
        return self._model

    def transcribe(
        self,
        audio_path: str,
        language: str = "ar",
        on_progress: ProgressCallback | None = None,
    ) -> TranscriptionResult:
        model = self._load()
        started = time.perf_counter()

        # "auto": let the model detect the language from the first 30 seconds.
        # vad_filter skips long silences: faster, and fewer invented words in silence.
        segments_iter, info = model.transcribe(
            audio_path,
            language=None if language == "auto" else language,
            beam_size=self.beam_size,
            vad_filter=self.vad_filter,
        )

        duration = float(info.duration or 0.0)
        segments: list[TimedText] = []
        # faster-whisper is lazy: work happens while we iterate.
        for segment in segments_iter:
            segments.append(TimedText(start=segment.start, end=segment.end, text=segment.text))
            if on_progress and duration > 0:
                on_progress(min(segment.end / duration, 1.0))

        if on_progress:
            on_progress(1.0)

        return TranscriptionResult(
            segments=segments,
            language=info.language or ("ar" if language == "auto" else language),
            duration_seconds=duration,
            model_name=self.name,
            processing_seconds=time.perf_counter() - started,
        )
