# ADR-003: CPU for development, Kaggle GPU for evaluation

## Status
Accepted

## Context
The development laptop has an AMD Radeon GPU. faster-whisper (CTranslate2)
accelerates only on NVIDIA GPUs with CUDA.

## Decision
- Development and local runs: CPU, `small` model, `int8` (`ASR_DEVICE=cpu`).
- Evaluation on SADA and comparison of model sizes: Kaggle notebooks with a
  free NVIDIA GPU (`evaluation/sada_eval_kaggle.ipynb`).
- Production: model size and device are environment variables
  (`ASR_MODEL_SIZE`, `ASR_DEVICE`, `ASR_COMPUTE_TYPE`), so a GPU node can be
  used without code changes.

## Consequences
- Local transcription is slower but enough to build and test the system.
- Tests never load a model (`ASR_ENGINE=fake`), so CI stays fast.
- Open question: GPU hosting or a hosted speech API for production; to be
  decided from the evaluation numbers (accuracy vs. cost).
