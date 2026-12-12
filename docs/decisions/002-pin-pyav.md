# ADR-002: Pin PyAV to version 14.x

## Status
Accepted

## Context
faster-whisper 1.2.1 calls `av.open(..., metadata_errors="ignore")`.
PyAV 19.x removed that argument, so transcription failed with
`TypeError: open() got an unexpected keyword argument 'metadata_errors'`.
PyAV 14.4.0 has no prebuilt wheel for Windows + Python 3.12, and building it
from source needs FFmpeg headers and a C compiler.

## Decision
Pin `av==14.2.0` in `backend/requirements-asr.txt`. On a new machine install
binary wheels only:

    pip install "av<15" --only-binary=:all:

## Consequences
- Transcription works on Windows, Linux (Docker) and Kaggle.
- Revisit when faster-whisper supports newer PyAV releases.
- Lesson: unpinned transitive dependencies can break working code without any
  change to our code. All dependencies are pinned (`requirements.txt`).
