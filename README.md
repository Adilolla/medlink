# MedLink

MedLink is a synthetic healthcare operations command center that closes the gap between a clinician’s treatment order and confirmed fulfillment. It supports consultation extraction, human review, exact pharmacy matching, transactional reservation, refrigeration-failure recovery, and supply replenishment.

This is an independent open-source application for Showcase Your Stuff. It has no mandatory Palantir, cloud, paid API, or hosted-model dependency. All patients, orders, pharmacies, inventory, and transcripts are fictional.

## What works

1. A synthetic consultation is extracted into a reviewable draft.
2. A clinician can edit the extracted instruction and approve the order.
3. The patient sees exact-match pharmacy options with distance, fulfillment time, inventory, and appointment evidence.
4. Reservation updates inventory and appointment capacity in SQLite.
5. A pharmacy operator quarantines a vaccine lot after simulated refrigeration failure.
6. Affected reservations remain visible while the patient confirms an exact-match alternative.
7. The network operator approves replenishment without pretending supplier stock has arrived.

## Run locally

Requirements: Python 3.11+ and Node.js 20+.

For a fresh standalone project, run:

```bash
bash START.command
```

The launcher installs dependencies into a private environment, builds the frontend, and serves both frontend and API at one loopback URL (normally http://127.0.0.1:5180/demo). Use the actual printed URL if the default port is occupied. Click **Start demo**, then open the role links. See [START_HERE.md](START_HERE.md) for troubleshooting and manual commands. Do not open `frontend/index.html` directly.

Verification:

```bash
.venv/bin/python -m pytest -q
npm run build --prefix frontend
.venv/bin/python scripts/benchmark.py
```

## Architecture

```mermaid
flowchart LR
  UI[React + TypeScript console] --> API[FastAPI REST API]
  API --> DB[(SQLite operational snapshot)]
  API --> DOMAIN[Existing deterministic domain logic]
  API --> AI[Optional Ollama extraction]
  AI -.unavailable.-> FALLBACK[Labelled synthetic fallback]
  DOMAIN --> AUDIT[Auditable workflow events]
  DOMAIN --> RECOVERY[Exact-match disruption recovery]
  RECOVERY --> SUPPLY[Shortfall + replenishment]
```

SQLite is the single operational source for the local app. The domain layer owns inventory, capacity, eligibility, ranking, idempotency, and state transitions. AI never approves treatment, chooses substitutions, or changes operational state.

## Technology decisions

- React, TypeScript, Vite, Tailwind-compatible styling, and Lucide icons provide the command-center UI.
- FastAPI and Pydantic provide typed request validation.
- SQLite provides zero-cost persistent local state and WAL-backed writes.
- Ollama runs locally at `127.0.0.1:11434` using `MEDLINK_OLLAMA_MODEL` (default `qwen2.5:3b`). The verified path grounds model-selected items to exact transcript spans; if Ollama is unavailable, the UI labels the deterministic fallback.
- whisper.cpp is optional; transcript input is the supported zero-dependency path.

## Measured results

December 7 source-archive verification: 25 Python tests passed (including 8 domain tests); the routing benchmark was rerun. The prior Mac run reported a passing frontend build and genuine grounded `qwen2.5:3b` inference. Its recorded model and HTTP measurements are in `docs/evidence/`. The archive repair environment could not install npm dependencies (registry DNS/cache unavailable), and has no local Ollama or Whisper; frontend/browser tests and live inference need a fresh run on the Mac. The synthetic benchmark processed 20 orders: exact-match success `20/20`, nearest-only baseline `10/20`, mean selected distance `2.224 km`. These are simulation results, not healthcare outcomes.

## Evidence and screenshots

The uploaded source contains existing screenshots from the prior implementation; these are not newly captured verification of the archive fixes.

![Clinician review](docs/screenshots/clinician-review.png)

[Patient options](docs/screenshots/patient-options.png) · [Disruption recovery](docs/screenshots/patient-recovery.png) · [Operations](docs/screenshots/supply-recovery.png)

See [the showcase guide](docs/SHOWCASE_DEMO.md) and [architecture](docs/ARCHITECTURE.md) for the recording workflow and scaling tradeoffs.

## Safety boundary

MedLink does not diagnose, prescribe, determine clinical eligibility, recommend substitutions, transmit orders, contact patients, or claim real-time inventory. Treatment drafts require clinician approval; recovery requires patient confirmation. External pharmacy and supplier behavior is simulated and labelled.

## Call-first redesign (latest source update)

- Dedicated `/demo` launcher. Full-width dark consultation canvas, floating call controls and collapsible care assistant. Live WebRTC camera and microphone are the default; the bundled audio replay is an explicit fallback.
- Separate mobile-first patient care journey with live approved treatment state, pharmacy options and a committed fulfillment activity trace.
- Persisted trace records actual approved-order, search, reservation, pickup, notification and recovery actions; operational supplier details are excluded from the patient projection. All mutations remain transaction-scoped.
- 27 Python tests passed, including trace persistence, scope and rollback. The original synthetic routing benchmark remains 20/20 vs 10/20 nearest-only. New UI TypeScript syntax checked; full build and Playwright still require installed npm dependencies (registry DNS unavailable in the archive environment). Earlier screenshots in `docs/screenshots/` are historical, not new captures.

Run `npm ci --prefix frontend`, `npm run build --prefix frontend`, and `npm test --prefix frontend` before recording. See `docs/SHOWCASE_DEMO.md` for the latest sequence.

## Current consolidated version
The latest UI and webcam patches are included. Start with [the concise handoff](MedLink_Low_Token_Handoff.md), [startup instructions](START_HERE.md), and [optional webcam instructions](WEBCAM_UPDATE.md). The final call-first references are in `medlink_ui_assets/latest/`. Current merged backend: 30 tests passed. Full frontend build and real webcam use remain unverified here. Older status notes and screenshots are historical.

### Live consultation (latest update)

Open both role links from one demo. On the Doctor screen confirm synthetic consent and start the consultation; on the Patient screen join with camera. Unmute both microphones to speak. The patient is the large remote video on the doctor screen; your camera is the inset. The assistant accepts speaker-labelled notes and optional 10-second local Whisper clips from either audio stream. Review and correct the text before ending the call and approving treatment. No automatic recording or continuous transcription; local Whisper must be installed for clips. Use only fictional dialogue. See [live call instructions](WEBCAM_UPDATE.md).
