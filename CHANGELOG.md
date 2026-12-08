## Minimal telehealth controls

- Removed the persistent source form and completion dock. Source selection and optional audio/transcript input remain in call settings.
- Patient name is a plain video caption; doctor self-view and translucent assistant remain.
- Compact consent/start and playback/end controls; ending the session opens treatment review and shows a call-ended status directly on the video.
- Updated browser assertions and presentation guide.

# Liquid-glass consultation redesign

- Replaced avatar-first call stage with a full-bleed original synthetic clinician portrait and labelled static preview.
- Moved the care assistant and call controls into translucent frosted-glass surfaces; preserved tab switching, consent, editable draft, approval and patient synchronization.
- Removed redundant identity/step panels from the doctor screen. No backend or clinical logic changes.
- The image is generated, not a real clinician or a live video feed.

## Latest call-first and agent trace update

- Separate `/demo` host launcher, immersive consultation canvas with floating assistant and controls, and mobile-first care journey.
- Added transaction-scoped fulfillment activity, patient-safe projection and operator audit.
- Added trace persistence/rollback tests, updated browser scenario and documentation. 27 Python tests passed; full frontend build blocked by unavailable npm registry.

## Source archive repair — December 7, 2026

- Isolated stale browser polling from new demo workspaces and serialized demo creation.
- Hardened speaker review, WAV validation, Origin parsing and database initialization.
- Reconciled documentation with current SQLite/Qwen configuration and existing screenshots.
- 25 Python tests passed; frontend verification blocked by unavailable npm dependencies.

# Changelog

## Presentation-focused launcher

- Simplified the primary launcher and navigation to Doctor and Patient.
- Retained pharmacy and supply-chain workflows in optional demo controls.
- Updated the showcase storyboard and browser test expectations.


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

- Clinician UI: call-first canvas, simulated participant inset, collapsible transcript/treatment assistant, responsive mobile layout, and assistant visibility browser regression checks.

## Standalone release

- Added `START.command` and a single-origin FastAPI launcher for the compiled frontend and API. Uses port 5180 or the next available port; no old Vite server or proxy required.
- Added static route tests and fresh-project startup instructions. 28 Python tests passed in the packaging environment; frontend compilation still requires registry access on the target Mac.

## Focused doctor and patient workflow
- Separate transcript and treatment assistant tabs, automatic switch at end of call, fixed approval footer, direct item removal.
- Compact patient portal with live visit-phase status only (no private draft or transcript), and a shared short visit identifier for demo pairing.
- 29 Python tests passed; changed TypeScript syntax checked. Full frontend build and browser test pending local verification (npm packages unavailable in repair environment).

### Patient-first clinician view
- Main call image now depicts the fictional patient Alex Reed, with Dr. Morgan Lee in a small picture-in-picture self-view.
- Lowered desktop glass tint and removed heavy nested card fills; retained a more opaque mobile panel for legibility.
- 29 Python tests pass; TypeScript syntax and static layout checks pass. Full React build/E2E not verified.

### Webcam and separate treatment review
- Optional role-specific live WebRTC camera views with opt-in media permission, muted microphone by default, and expiring role-scoped signaling; recorded demo retained.
- Treatment review uses a raised, independently backed card over the translucent assistant.
- Added signaling regression and browser webcam test (browser test not run in archive environment). No automatic live audio transcription or production video deployment claimed.

### Local verification

- Restored the latest call-first resume package in the existing checkout and verified the production launcher.
- Stabilized the synthetic camera join test and verified decoded video in both role views.

- Persisted Doctor hang-up immediately, including when treatment review still needs a transcript. Verified both roles with real camera and microphone tracks.

- Added two-party consent for local live-call transcription. Doctor hang-up transcribes the call and opens treatment review for clinician approval.

- Prefer the cached English small Whisper model for live calls. Accept explicit spoken order forms such as “I’m ordering” while keeping negated and historical statements out of treatment drafts.

- Fixed a timing conflict when Patient recording consent and Doctor call start use the same workspace revision. Approval and booking still require the current revision.
