# MedLink

MedLink is a synthetic, operational treatment-fulfillment workflow for the Palantir Build the Future challenge. It connects a fictional consultation to clinician-reviewed treatment orders, exact inventory and appointment matching, atomic reservation, disruption recovery, and replenishment approval.

This repository contains the local domain foundation and the Foundry/AIP deployment specification. The local implementation is a deterministic test adapter; it is not presented as a deployed Foundry application. No real patient, prescription, pharmacy, or healthcare-system data is used.

## Current status

Phase 1 and the local foundation of Phases 2–3 are implemented: reproducible fixtures, typed domain contracts, extraction validation, matching, reservation, quarantine/recovery, replenishment, tests, and benchmark tooling. Native Foundry enrollment/configuration remains environment-dependent and is documented in [docs/FOUNDRY_SETUP.md](docs/FOUNDRY_SETUP.md).

## Quick start

Requires Python 3.11+ (standard library only).

```bash
python3 data/generate.py
python3 -m unittest discover -s packages/domain/tests -v
python3 scripts/benchmark.py
```

The fixture generator uses a fixed seed and demo clock. It writes only synthetic CSV/JSON data under `data/seed` and `data/scenarios`. See [docs/DEMO.md](docs/DEMO.md) for the three-minute walkthrough and [docs/STATUS.md](docs/STATUS.md) for evidence and blockers.

## Architecture

```mermaid
flowchart TD
  T[Synthetic transcript] --> A[AIP Logic extraction]
  A --> D[Draft TreatmentOrder]
  D --> C[Clinician approval Action]
  C --> O[Approved order]
  O --> M[Deterministic exact-match function]
  M --> P[Patient choice]
  P --> R[ReserveTreatment Action]
  R --> F[Pharmacy fulfillment]
  Q[QuarantineLot Action] --> X[Flag affected reservations]
  X --> M
  X --> S[Shortfall calculation]
  S --> U[ApproveReplenishment Action]
```

Foundry is intended to own operational state through Ontology objects and Actions. AIP extracts explicit clinician intent into a reviewable draft; deterministic rules own safety-critical matching, capacity, inventory, and state transitions.

## Technology and cost

The local foundation uses Python 3 standard library and `unittest`; it makes no network calls. The target incremental development cost is `$0`, subject to the user’s Foundry enrollment allowances. Native AIP model availability, quotas, and permissions must be verified in the target enrollment before any live run.

## Repository map

- `packages/domain/`: canonical domain contracts and deterministic workflow logic.
- `data/`: deterministic synthetic fixture generation and scenarios.
- `foundry/`: Ontology, Action, Workshop, and AIP configuration specifications.
- `docs/`: architecture, setup, demo, evaluation, status, and decision records.
- `scripts/benchmark.py`: measured synthetic baseline comparison.

## Safety boundary

This is a demonstration system. It does not diagnose, prescribe, determine clinical eligibility, recommend substitutions, transmit orders, contact patients, or claim real-time inventory. Treatment orders require clinician approval; consequential operational actions require the relevant human approval.

