# ADR-005: S3-compatible object storage

## Status
Accepted

## Context
The API stores uploads; the worker reads them. In Kubernetes they run in
different pods (often on different nodes) and cannot share a local folder.

## Decision
- A `Storage` interface with two implementations: `LocalStorage` (folder on
  disk, development) and `S3Storage` (any S3-compatible service).
- MinIO in Docker Compose and Kubernetes; AWS S3 or another provider later by
  changing `S3_ENDPOINT_URL` and credentials.
- Storage keys are generated (`<user_id>/<job_id>.<ext>`); user filenames are
  never used as paths (prevents path traversal).

## Consequences
- Stateless API and worker pods: any replica can handle any job.
- The worker downloads the file to a temporary path before transcription.
