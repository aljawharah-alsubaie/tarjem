"""Group transcript segments into chunks for search.

The speech engine returns short segments (a few seconds each). One segment
is often too short to answer a question, and the whole transcript is too
long to send to a language model. Chunks are the middle ground: a window
of consecutive segments, with a small overlap so an answer that crosses a
boundary is not lost. Every chunk keeps its start/end time, which is how
answers can point back to the exact moment in the recording.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TimedText:
    start: float
    end: float
    text: str


def build_chunks(
    segments: list[TimedText],
    max_words: int = 120,
    overlap_segments: int = 1,
) -> list[TimedText]:
    if max_words <= 0:
        raise ValueError("max_words must be positive")
    if overlap_segments < 0:
        raise ValueError("overlap_segments cannot be negative")

    chunks: list[TimedText] = []
    window: list[TimedText] = []
    words_in_window = 0

    def flush() -> None:
        if window:
            chunks.append(
                TimedText(
                    start=window[0].start,
                    end=window[-1].end,
                    text=" ".join(s.text.strip() for s in window).strip(),
                )
            )

    for segment in segments:
        if not segment.text.strip():
            continue
        words = len(segment.text.split())
        if window and words_in_window + words > max_words:
            flush()
            keep = window[-overlap_segments:] if overlap_segments else []
            # Never let the overlap alone fill a chunk.
            if sum(len(s.text.split()) for s in keep) + words > max_words:
                keep = []
            window = list(keep)
            words_in_window = sum(len(s.text.split()) for s in window)
        window.append(segment)
        words_in_window += words

    flush()
    return chunks
