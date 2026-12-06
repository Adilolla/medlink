# Implementation status

## Done

- Independent repository initialized in the requested project directory.
- Deterministic synthetic seed data and replayable signature scenario.
- Local typed-by-contract domain adapter for order approval, exact matching, reservation, quarantine/recovery, and replenishment.
- Automated tests covering invariants, idempotency, stale/quarantined/expired inventory, no-match behavior, recovery, and supplier allocation.
- Foundry Ontology/Actions/Workshop and AIP extraction specifications.

## Blocked / not claimed

- Native Foundry access, enrollment identifiers, model availability, quotas, and permissions were not available in this workspace. No native resource or live AIP result is claimed.
- Screenshots/GIFs and native Workshop verification require an authenticated Foundry enrollment.

## Next smallest action

Open `docs/FOUNDRY_SETUP.md`, confirm an allowed AIP model and project permissions, then create the listed Ontology objects and first `ApproveTreatmentOrder` Action. Export only non-sensitive generated types/configuration needed for the next integration step.

## Evidence

Run `python3 -m unittest discover -s packages/domain/tests -v` and `python3 scripts/benchmark.py`. Results must be recorded from the current run; this file intentionally does not invent native Foundry metrics.
