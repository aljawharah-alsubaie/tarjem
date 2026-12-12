"""Speech-recognition error metrics, implemented from scratch.

WER (word error rate)      = (S + D + I) / N, over words
CER (character error rate) = (S + D + I) / N, over characters

S = substitutions, D = deletions, I = insertions, N = length of the reference.
WER can exceed 1.0 when the hypothesis has many extra words.

We implement edit distance ourselves (instead of only calling a library)
so the definition is visible and testable. The evaluation scripts also
cross-check against `jiwer`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.text.arabic import normalize_arabic


@dataclass(frozen=True)
class ErrorCounts:
    substitutions: int
    deletions: int
    insertions: int
    reference_length: int

    @property
    def errors(self) -> int:
        return self.substitutions + self.deletions + self.insertions

    @property
    def rate(self) -> float:
        if self.reference_length == 0:
            return 0.0 if self.errors == 0 else 1.0
        return self.errors / self.reference_length


def edit_counts(reference: Sequence[str], hypothesis: Sequence[str]) -> ErrorCounts:
    """Levenshtein alignment that also reports the type of each error."""
    rows, cols = len(reference) + 1, len(hypothesis) + 1
    # cost[i][j] = (total, subs, dels, ins) for reference[:i] vs hypothesis[:j]
    cost = [[(0, 0, 0, 0)] * cols for _ in range(rows)]
    for i in range(1, rows):
        cost[i][0] = (i, 0, i, 0)
    for j in range(1, cols):
        cost[0][j] = (j, 0, 0, j)

    for i in range(1, rows):
        for j in range(1, cols):
            if reference[i - 1] == hypothesis[j - 1]:
                cost[i][j] = cost[i - 1][j - 1]
                continue
            t, s, d, n = cost[i - 1][j - 1]
            substitution = (t + 1, s + 1, d, n)
            t, s, d, n = cost[i - 1][j]
            deletion = (t + 1, s, d + 1, n)
            t, s, d, n = cost[i][j - 1]
            insertion = (t + 1, s, d, n + 1)
            cost[i][j] = min(substitution, deletion, insertion)

    _, subs, dels, ins = cost[-1][-1]
    return ErrorCounts(subs, dels, ins, len(reference))


def wer(reference: str, hypothesis: str, normalize: bool = True) -> float:
    if normalize:
        reference, hypothesis = normalize_arabic(reference), normalize_arabic(hypothesis)
    return edit_counts(reference.split(), hypothesis.split()).rate


def cer(reference: str, hypothesis: str, normalize: bool = True) -> float:
    if normalize:
        reference, hypothesis = normalize_arabic(reference), normalize_arabic(hypothesis)
    # Spaces are ignored for CER so word-boundary mistakes count once.
    return edit_counts(list(reference.replace(" ", "")), list(hypothesis.replace(" ", ""))).rate
