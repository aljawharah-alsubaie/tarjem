"""Measure speech-recognition accuracy on SADA (Saudi Audio Dataset for Arabic).

SADA ships full episodes (16 kHz mono WAV) plus CSV files (train/valid/test)
where each row is one segment: FileName, SegmentStart, SegmentEnd,
SpeakerDialect, Environment, GroundTruthText, ProcessedText, ...

This script:
  1. samples segments from a SADA CSV (optionally N per dialect),
  2. cuts each segment out of its episode,
  3. transcribes it with faster-whisper,
  4. computes WER and CER, raw and after Arabic normalization,
  5. aggregates overall, per dialect and per recording environment.

Corpus-level WER = total errors / total reference words (not the mean of
per-segment WERs, which over-weights very short segments).

Example (Kaggle, GPU):
    python evaluation/sada_eval.py --csv data/test.csv --audio-root data \
        --model large-v3 --device cuda --compute-type float16 --per-dialect 50

Example (laptop, CPU, quick check):
    python evaluation/sada_eval.py --csv data/test.csv --audio-root data --limit 20
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

import pandas as pd
from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.text.arabic import normalize_arabic  # noqa: E402
from app.text.metrics import edit_counts  # noqa: E402

SAMPLE_RATE = 16_000


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--csv", required=True, help="SADA CSV file, usually test.csv")
    parser.add_argument("--audio-root", required=True, help="Folder that contains batch_*/ audio")
    parser.add_argument("--model", default="small", help="tiny, base, small, medium, large-v3, ...")
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    parser.add_argument("--compute-type", default="int8", help="int8 (CPU), float16 (GPU)")
    parser.add_argument("--beam-size", type=int, default=5)
    parser.add_argument("--reference-column", default="ProcessedText")
    parser.add_argument("--limit", type=int, default=None, help="Max segments in total")
    parser.add_argument("--per-dialect", type=int, default=None, help="Max segments per dialect")
    parser.add_argument("--min-seconds", type=float, default=1.0, help="Skip very short segments")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", default="evaluation/results")
    return parser.parse_args()


def select_segments(df: pd.DataFrame, args: argparse.Namespace) -> pd.DataFrame:
    df = df.dropna(subset=[args.reference_column, "FileName"]).copy()
    df["SegmentLength"] = df["SegmentEnd"].astype(float) - df["SegmentStart"].astype(float)
    df = df[df["SegmentLength"] >= args.min_seconds]
    df = df[df[args.reference_column].astype(str).str.strip() != ""]
    if args.per_dialect:
        # Shuffle, then keep the first N rows of each dialect (balanced sample).
        df = (
            df.sample(frac=1, random_state=args.seed)
            .groupby("SpeakerDialect")
            .head(args.per_dialect)
        )
    if args.limit:
        df = df.sample(min(len(df), args.limit), random_state=args.seed)
    # Group by file so each episode is decoded once.
    return df.sort_values(["FileName", "SegmentStart"]).reset_index(drop=True)


@lru_cache(maxsize=2)
def load_episode(path: str):
    from faster_whisper import decode_audio

    return decode_audio(path, sampling_rate=SAMPLE_RATE)


def counts_for(reference: str, hypothesis: str, normalize: bool) -> tuple[int, int, int, int]:
    if normalize:
        reference, hypothesis = normalize_arabic(reference), normalize_arabic(hypothesis)
    words = edit_counts(reference.split(), hypothesis.split())
    chars = edit_counts(list(reference.replace(" ", "")), list(hypothesis.replace(" ", "")))
    return words.errors, words.reference_length, chars.errors, chars.reference_length


def aggregate(rows: list[dict], key: str | None) -> dict[str, dict[str, float]]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[str(row[key]) if key else "all"].append(row)
    result = {}
    for name, items in sorted(groups.items()):
        def rate(err: str, ref: str) -> float:
            total_ref = sum(r[ref] for r in items)
            return sum(r[err] for r in items) / total_ref if total_ref else 0.0

        result[name] = {
            "segments": len(items),
            "audio_minutes": round(sum(r["seconds"] for r in items) / 60, 1),
            "wer_raw": round(rate("word_err_raw", "word_ref_raw"), 4),
            "wer_normalized": round(rate("word_err_norm", "word_ref_norm"), 4),
            "cer_normalized": round(rate("char_err_norm", "char_ref_norm"), 4),
        }
    return result


def to_markdown(title: str, table: dict[str, dict[str, float]]) -> str:
    lines = [
        f"### {title}",
        "",
        "| Group | Segments | Minutes | WER raw | WER normalized | CER normalized |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, m in table.items():
        lines.append(
            f"| {name} | {m['segments']} | {m['audio_minutes']} | {m['wer_raw']:.1%} | "
            f"{m['wer_normalized']:.1%} | {m['cer_normalized']:.1%} |"
        )
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    from faster_whisper import WhisperModel

    df = select_segments(pd.read_csv(args.csv), args)
    print(f"Evaluating {len(df)} segments from {df['FileName'].nunique()} episodes")

    model = WhisperModel(args.model, device=args.device, compute_type=args.compute_type)
    audio_root = Path(args.audio_root)
    rows: list[dict] = []
    started = time.perf_counter()

    for record in tqdm(df.itertuples(index=False), total=len(df)):
        audio = load_episode(str(audio_root / record.FileName))
        start = int(float(record.SegmentStart) * SAMPLE_RATE)
        end = int(float(record.SegmentEnd) * SAMPLE_RATE)
        segments, _ = model.transcribe(
            audio[start:end], language="ar", beam_size=args.beam_size, vad_filter=False
        )
        hypothesis = " ".join(s.text.strip() for s in segments)
        reference = str(getattr(record, args.reference_column))

        w_raw, wr_raw, _, _ = counts_for(reference, hypothesis, normalize=False)
        w_norm, wr_norm, c_norm, cr_norm = counts_for(reference, hypothesis, normalize=True)
        rows.append(
            {
                "segment_id": record.SegmentID,
                "file": record.FileName,
                "dialect": record.SpeakerDialect,
                "environment": record.Environment,
                "seconds": float(record.SegmentEnd) - float(record.SegmentStart),
                "reference": reference,
                "hypothesis": hypothesis,
                "word_err_raw": w_raw,
                "word_ref_raw": wr_raw,
                "word_err_norm": w_norm,
                "word_ref_norm": wr_norm,
                "char_err_norm": c_norm,
                "char_ref_norm": cr_norm,
            }
        )

    elapsed = time.perf_counter() - started
    audio_seconds = sum(r["seconds"] for r in rows)
    summary = {
        "model": args.model,
        "device": args.device,
        "compute_type": args.compute_type,
        "csv": args.csv,
        "reference_column": args.reference_column,
        "segments": len(rows),
        "processing_seconds": round(elapsed, 1),
        "real_time_factor": round(elapsed / audio_seconds, 3) if audio_seconds else None,
        "created_at": datetime.now(UTC).isoformat(),
        "overall": aggregate(rows, None)["all"],
        "by_dialect": aggregate(rows, "dialect"),
        "by_environment": aggregate(rows, "environment"),
    }

    run_dir = Path(args.output) / f"{datetime.now():%Y%m%d-%H%M%S}-{args.model}"
    run_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(run_dir / "segments.csv", index=False, encoding="utf-8")
    (run_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), "utf-8")
    report = "\n\n".join(
        [
            f"## SADA evaluation — `{args.model}` ({args.device}, {args.compute_type})",
            f"{len(rows)} segments, {audio_seconds / 60:.1f} min of audio, "
            f"real-time factor {summary['real_time_factor']}",
            to_markdown("Overall", {"all": summary["overall"]}),
            to_markdown("By dialect", summary["by_dialect"]),
            to_markdown("By environment", summary["by_environment"]),
        ]
    )
    (run_dir / "report.md").write_text(report, "utf-8")
    print(report)
    print(f"\nSaved to {run_dir}")


if __name__ == "__main__":
    main()
