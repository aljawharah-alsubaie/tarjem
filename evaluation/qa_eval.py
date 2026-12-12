"""Evaluate question answering against a golden set.

A golden set is a JSONL file; each line is one question written by a person:

    {"recording": "meeting-demo", "question": "متى موعد التسليم؟",
     "answer": "نهاية الشهر", "start": 9.5, "end": 15.0}

Use "answer": null for questions that the recording does NOT answer: the
system should then say it did not find an answer instead of inventing one.

Transcripts are JSON files named <recording>.json with
    {"segments": [{"start": 0.0, "end": 4.0, "text": "..."}]}

Run it twice to see how speech-recognition errors hurt answers:
  - with human transcripts (from SADA GroundTruthText), and
  - with machine transcripts (from the speech engine).

Metrics
  retrieval_hit@k  a returned source overlaps the gold time range
  answer_f1        word-overlap F1 between answer and gold answer (normalized)
  abstain_accuracy for unanswerable questions: did it say "not found"?

Example:
    python evaluation/qa_eval.py --golden evaluation/golden_set/demo.jsonl \
        --transcripts evaluation/golden_set/transcripts
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.llm.client import get_chat_model  # noqa: E402
from app.qa.answer import answer_question  # noqa: E402
from app.text.arabic import tokenize  # noqa: E402
from app.text.chunking import TimedText, build_chunks  # noqa: E402


def token_f1(prediction: str, gold: str) -> float:
    pred, ref = tokenize(prediction), tokenize(gold)
    if not pred or not ref:
        return float(pred == ref)
    common = sum((Counter(pred) & Counter(ref)).values())
    if common == 0:
        return 0.0
    precision, recall = common / len(pred), common / len(ref)
    return 2 * precision * recall / (precision + recall)


def overlaps(a_start: float, a_end: float, b_start: float, b_end: float) -> bool:
    return a_start < b_end and b_start < a_end


def load_transcript(folder: Path, recording: str) -> list[TimedText]:
    data = json.loads((folder / f"{recording}.json").read_text("utf-8"))
    return [TimedText(float(s["start"]), float(s["end"]), s["text"]) for s in data["segments"]]


def evaluate(golden_path: Path, transcripts: Path, top_k: int, chunk_words: int) -> dict:
    model = get_chat_model()
    cache: dict[str, tuple[list[TimedText], list[TimedText]]] = {}
    answerable, unanswerable = [], []

    for line in golden_path.read_text("utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if item["recording"] not in cache:
            segments = load_transcript(transcripts, item["recording"])
            cache[item["recording"]] = (build_chunks(segments, max_words=chunk_words), segments)
        chunks, segments = cache[item["recording"]]
        result = answer_question(item["question"], chunks, model, top_k=top_k, segments=segments)

        if item.get("answer") is None:
            unanswerable.append(not result.found)
            continue
        hit = any(overlaps(s.start, s.end, item["start"], item["end"]) for s in result.sources)
        answerable.append(
            {"question": item["question"], "hit": hit, "f1": token_f1(result.answer, item["answer"])}
        )

    def mean(values):
        values = list(values)
        return round(sum(values) / len(values), 4) if values else None

    return {
        "answered_by": model.name if model else "extractive",
        "questions": len(answerable) + len(unanswerable),
        f"retrieval_hit@{top_k}": mean(a["hit"] for a in answerable),
        "answer_f1": mean(a["f1"] for a in answerable),
        "abstain_accuracy": mean(unanswerable),
        "misses": [a["question"] for a in answerable if not a["hit"]],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--golden", required=True, type=Path)
    parser.add_argument("--transcripts", required=True, type=Path)
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--chunk-words", type=int, default=120)
    parser.add_argument("--min-hit-rate", type=float, default=None, help="Fail below this (for CI)")
    args = parser.parse_args()

    report = evaluate(args.golden, args.transcripts, args.top_k, args.chunk_words)
    print(json.dumps(report, ensure_ascii=False, indent=2))

    hit_rate = report[f"retrieval_hit@{args.top_k}"]
    if args.min_hit_rate is not None and (hit_rate or 0) < args.min_hit_rate:
        sys.exit(f"retrieval hit rate {hit_rate} is below {args.min_hit_rate}")


if __name__ == "__main__":
    main()
