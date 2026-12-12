from functools import lru_cache

from app.asr.base import SpeechEngine, TranscriptionResult
from app.core.config import get_settings


@lru_cache
def get_engine() -> SpeechEngine:
    """Build the engine selected in settings. Cached: one model per process."""
    settings = get_settings()
    if settings.asr_engine == "fake":
        from app.asr.fake_engine import FakeEngine

        return FakeEngine()

    from app.asr.whisper_engine import WhisperEngine

    return WhisperEngine(
        model_size=settings.asr_model_size,
        device=settings.asr_device,
        compute_type=settings.asr_compute_type,
    )


__all__ = ["SpeechEngine", "TranscriptionResult", "get_engine"]
