# ADR-008: JWT for people, hashed API keys for programs

## Status
Accepted

## Decision
- Passwords: PBKDF2-HMAC-SHA256, random salt, 600,000 iterations (OWASP
  guidance), constant-time comparison.
- People log in and receive a signed JWT (12 h). The API verifies it without a
  database lookup.
- Programs use API keys (`trj_...`). Only the SHA-256 hash is stored; the key
  is shown once. Keys can be revoked and record `last_used_at`.
- Login and registration are rate limited per IP; every user is rate limited
  per minute and per hour for uploads.
- Users can only see their own jobs; other users' jobs return 404 (not 403),
  so ids cannot be probed.

## Trade-off
The web app keeps the token in `localStorage`, which is readable by
JavaScript if an XSS bug ever exists. An httpOnly cookie avoids that but needs
CSRF protection. Accepted for now; revisit before handling sensitive data.
