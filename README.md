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

```bash
python3 -m pip install -r requirements.txt
python3 -m uvicorn backend.main:app --reload --port 8000

# in another terminal
cd frontend && npm install && npm run dev
```

Open http://localhost:5173. Use the four views in order: Consultation → Fulfillment → Pharmacy ops → Supply chain. Reset restores the deterministic scenario.

Verification:

```bash
PYTHONPATH=. pytest -q
npm run build --prefix frontend
python3 scripts/benchmark.py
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

Latest local verification: 12 backend tests passed, the frontend production build passed, direct Ollama JSON inference passed, and the live MedLink extraction endpoint returned `ai_provider: ollama` with grounded evidence using `qwen2.5:3b`. The synthetic benchmark processed 20 orders: exact-match success `20/20`, nearest-only baseline `10/20`, mean selected distance `2.224 km`. These are simulation results, not healthcare outcomes.

## Evidence and screenshots

The application was visually inspected in the local browser. Native screenshot export was attempted, but the host display denied capture permission; no synthetic or unverified screenshots are included. Run the app locally and follow [`docs/SHOWCASE_DEMO.md`](docs/SHOWCASE_DEMO.md) to capture the four views on a machine with display capture permission.

## Safety boundary

MedLink does not diagnose, prescribe, determine clinical eligibility, recommend substitutions, transmit orders, contact patients, or claim real-time inventory. Treatment drafts require clinician approval; recovery requires patient confirmation. External pharmacy and supplier behavior is simulated and labelled.
