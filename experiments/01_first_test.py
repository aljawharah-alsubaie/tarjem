import sys
import jiwer
from faster_whisper import WhisperModel

audio_path = sys.argv[1]
reference = "الجو اليوم حار جدا وبروح الدوام بدري"

print("Loading model...")
model = WhisperModel("small", device="cpu", compute_type="int8")

print("Transcribing...")
segments, info = model.transcribe(audio_path, language="ar")
hypothesis = " ".join(segment.text.strip() for segment in segments)

error_rate = jiwer.wer(reference, hypothesis)

result = (
    f"Reference:  {reference}\n"
    f"Hypothesis: {hypothesis}\n"
    f"WER: {error_rate:.0%}\n"
)

with open("experiments/result.txt", "w", encoding="utf-8") as f:
    f.write(result)

print(result)
print("Saved to experiments/result.txt")
