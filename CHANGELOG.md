# Changelog

## 0.2.0 - 2026-12-06

- Replaced mandatory Foundry/AIP/Workshop architecture with an independent FastAPI, SQLite, React, and TypeScript application.
- Added four operational views, optional Ollama extraction, physician correction, persistent state, live REST endpoints, and recovery workflow UI.
- Added API integration tests, frontend production build, and local smoke-test instructions.
- Added SQLite snapshot rehydration and restart coverage.

## 0.1.0 - 2026-12-06

- Added deterministic synthetic MedLink fixtures and core domain contracts.
- Added extraction validation, exact-match ranking, reservation, disruption recovery, and replenishment logic.
- Added unit/integration tests, benchmark script, and Foundry/AIP setup specifications.
# Unreleased

- Verified local Ollama `qwen2.5:3b` structured extraction end to end.
- Added schema validation and deterministic transcript evidence grounding for model output.
- Recorded the display-permission screenshot limitation without adding fabricated assets.

## Unreleased

- Hardened order mutation endpoints against wrong order IDs and tampered pharmacy option payloads.
- Added regression coverage for pre-extraction approval and server-side option resolution.


## 0.3.0 — December 7, 2026

- Added role-scoped synthetic workspaces with consent-gated consultation replay, transcript paste, optional Whisper transcription, grounded Qwen extraction and clinician selection.
- Added versioned, idempotent pickup, patient-confirmed recovery, pharmacy status and replenishment using transactional SQLite snapshots.
