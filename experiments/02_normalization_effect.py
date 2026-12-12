"""Experiment 2: how much of the error is only spelling?

Transcribes one recording with the project's engine, then compares the
error rate before and after Arabic normalization.

Run from the repository root (with the backend environment active):
    python experiments/02_normalization_effect.py experiments/my_voice.m4a "النص اللي قلتيه بالضبط"
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.asr.whisper_engine import WhisperEngine  # noqa: E402
from app.text.arabic import normalize_arabic  # noqa: E402
from app.text.metrics import cer, edit_counts, wer  # noqa: E402

audio_path, reference = sys.argv[1], sys.argv[2]

engine = WhisperEngine(model_size="small", device="cpu", compute_type="int8")
result = engine.transcribe(audio_path, language="ar")
hypothesis = result.text

counts = edit_counts(normalize_arabic(reference).split(), normalize_arabic(hypothesis).split())

report = f"""Reference : {reference}
Hypothesis: {hypothesis}

WER raw        : {wer(reference, hypothesis, normalize=False):.0%}
WER normalized : {wer(reference, hypothesis):.0%}
CER normalized : {cer(reference, hypothesis):.0%}

Errors (normalized): {counts.substitutions} substitutions, {counts.deletions} deletions, \
{counts.insertions} insertions, out of {counts.reference_length} words

Audio: {result.duration_seconds:.1f}s, processing: {result.processing_seconds:.1f}s, \
real-time factor: {result.real_time_factor:.2f}
"""

Path("experiments/result_02.txt").write_text(report, encoding="utf-8")
print(report)
print("Saved to experiments/result_02.txt")
