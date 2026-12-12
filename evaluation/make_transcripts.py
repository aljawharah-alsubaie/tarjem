"""Build transcript JSON files for the QA golden set.

Two sources, so you can compare them with qa_eval.py:

  --source human    use SADA's human transcription (GroundTruthText)
  --source machine  run the speech engine on the episode audio

Example:
    python evaluation/make_transcripts.py --csv data/test.csv --audio-root data \
        --files batch_1/6k_SBA_100_0.wav --source human --out evaluation/data/human
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd


def recording_id(file_name: str) -> str:
    return Path(file_name).stem


def from_human(df: pd.DataFrame, file_name: str, column: str) -> list[dict]:
    rows = df[df["FileName"] == file_name].sort_values("SegmentStart")
    return [
        {"start": float(r.SegmentStart), "end": float(r.SegmentEnd), "text": str(getattr(r, column))}
        for r in rows.itertuples(index=False)
        if isinstance(getattr(r, column), str)
    ]


def from_machine(audio_path: Path, model_size: str, device: str, compute_type: str) -> list[dict]:
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device=device, compute_type=compute_type)
    segments, _ = model.transcribe(str(audio_path), language="ar", vad_filter=True)
    return [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in segments]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--csv", required=True)
    parser.add_argument("--audio-root", default=".")
    parser.add_argument("--files", nargs="+", required=True, help="FileName values from the CSV")
    parser.add_argument("--source", choices=["human", "machine"], required=True)
    parser.add_argument("--column", default="GroundTruthText")
    parser.add_argument("--model", default="small")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--compute-type", default="int8")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    df = pd.read_csv(args.csv)
    args.out.mkdir(parents=True, exist_ok=True)
    for file_name in args.files:
        if args.source == "human":
            segments = from_human(df, file_name, args.column)
        else:
            segments = from_machine(
                Path(args.audio_root) / file_name, args.model, args.device, args.compute_type
            )
        target = args.out / f"{recording_id(file_name)}.json"
        target.write_text(json.dumps({"segments": segments}, ensure_ascii=False, indent=1), "utf-8")
        print(f"{file_name}: {len(segments)} segments -> {target}")


if __name__ == "__main__":
    main()
