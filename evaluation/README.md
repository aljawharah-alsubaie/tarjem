# Evaluation

"It works" is not a measurement. These scripts turn quality into numbers that
can be compared between models, settings and code changes.

| Script | Measures | Data |
|---|---|---|
| `sada_eval.py` | Speech recognition: WER and CER, overall, per dialect, per environment | SADA (SDAIA) |
| `qa_eval.py` | Question answering: retrieval hit rate, answer F1, abstaining on unanswerable questions | Golden set (JSONL) |
| `make_transcripts.py` | Builds human or machine transcripts so `qa_eval.py` can compare them | SADA |
| `sada_eval_kaggle.ipynb` | Runs `sada_eval.py` on a free Kaggle GPU for several model sizes | SADA |

## Speech recognition on SADA

Download the SADA test CSV and the episodes you need (see the notebook), then:

```bash
pip install -r backend/requirements-eval.txt
python evaluation/sada_eval.py --csv data/test.csv --audio-root data --limit 20            # CPU, quick
python evaluation/sada_eval.py --csv data/test.csv --audio-root data \
    --model large-v3 --device cuda --compute-type float16 --per-dialect 50                 # GPU
```

Each run writes `evaluation/results/<time>-<model>/` with `segments.csv` (every
segment with reference and hypothesis), `summary.json` and `report.md`.

**Raw vs normalized WER.** Raw WER counts spelling-only differences (إلى/الى,
مدرسة/مدرسه) as errors. Normalized WER applies the same Arabic normalization to
both texts first (`backend/app/text/arabic.py`). Always report which one you use.

## Question answering golden set

```bash
python evaluation/qa_eval.py --golden evaluation/golden_set/demo.jsonl \
    --transcripts evaluation/golden_set/transcripts --chunk-words 20
```

The demo set runs in CI: if a change makes retrieval worse, the build fails.

To measure how speech errors hurt answers, write questions about a few SADA
episodes, then evaluate twice:

```bash
python evaluation/make_transcripts.py --csv data/test.csv --files batch_1/6k_SBA_100_0.wav \
    --source human --out evaluation/data/human
python evaluation/make_transcripts.py --csv data/test.csv --audio-root data \
    --files batch_1/6k_SBA_100_0.wav --source machine --out evaluation/data/machine
python evaluation/qa_eval.py --golden my_questions.jsonl --transcripts evaluation/data/human
python evaluation/qa_eval.py --golden my_questions.jsonl --transcripts evaluation/data/machine
```

The gap between the two results is the cost of recognition errors.

## Licence

SADA is released for non-commercial use (CC BY-NC-SA 4.0). Do not commit the
audio or CSV files; `evaluation/data/` and `evaluation/results/` are git-ignored.
