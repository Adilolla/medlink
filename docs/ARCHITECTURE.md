# Architecture and scaling

MedLink runs as a local modular monolith. The React client uses one FastAPI API and a SQLite file. Each new demo owns an independent copy of the synthetic visit, inventory, appointments, suppliers and audit. The two seeded fulfillment sites and a third unavailable site make the scenario repeatable.

```mermaid
flowchart LR
  C[Clinician] --> API[FastAPI role-scoped workspace]
  P[Patient] --> API
  O[Pharmacy and network operators] --> API
  API --> T[Consent and consultation]
  T --> W[Optional local whisper.cpp]
  T --> Q[Ollama Qwen]
  Q --> E[Catalog and transcript grounding]
  T --> E
  E --> A[Physician selection and approval]
  API --> F[Bounded fulfillment workflow]
  F --> M[Exact match and ranking]
  F --> B[Simulated booking gateway]
  API --> D[Quarantine and recovery]
  D --> B
  D --> R[Replenishment proposals]
  A --> DB[(SQLite workspace)]
  B --> DB
  R --> DB
  DB --> V[Role views and audit]
  V --> API
```

## Storage and consistency

| SQLite table | Contents and access |
| --- | --- |
| `state(key,value)` | Existing legacy snapshots. New endpoints preserve this separate keyspace. |
| `workspaces(id,data)` | One bounded JSON aggregate per demo, including workflow, revision, recording consent, draft, approved fields, location, holds, booking, proposals, receipts, notifications and audit. |
| `workspace_roles(workspace,role,token)` | Role-bound SHA-256 digests of random bearer capabilities. The composite primary key binds a role to one workspace. |

Each workspace mutation opens a fresh SQLite connection, takes `BEGIN IMMEDIATE`, reloads the authoritative aggregate, verifies role and revision, and commits the updated aggregate and idempotency receipt together. A failed gateway step rolls back the complete transaction. Replaying a matching key returns current state even after the revision advances. Reusing it for a different selection returns a conflict. Existing SQLite files gain new tables without rewriting the original snapshot. The demo uses a fixed inventory clock of January 15, 2026 at 13:00 UTC. Audit timestamps use actual UTC.

The browser polls every 1.3 seconds after the preceding request finishes, retains the highest observed revision and refreshes after a conflict. State survives server restart. A host can start a new isolated scenario while existing role links keep their original data. Host links open independent role views using URL fragments, then strip the fragment and keep the capability in tab session storage. The initial host controls all four roles in its own demo.

## Decisions and failure handling

- Recording starts with explicit demo consent. Uploaded WAVs are limited to two minutes and deleted after local transcription. Whisper provides text. A clinician supplies speaker labels for uploaded audio. The timed fixture uses prerecorded speech and a visible replay label.
- Qwen selects catalog identifiers through a constrained schema. A conservative speaker and explicit-intent check verifies each selection and derives quantity, strength, form and evidence from the source. Uncertain or conflicting mentions remain available for manual review. Unsupported phrasing can require manual entry. The model has no operational tools. Local inference has a 30-second request timeout and explicit retry. An unavailable provider produces a labelled deterministic draft.
- The physician can add, exclude or edit catalog items and approve only a completed review. Quantity and instructions are required. Dose, strength and form can stay unspecified. Only the approved order becomes visible to the patient.
- The fulfillment workflow checks exact products, lot status, freshness, expiry, sufficient units, distance, appointment capability and capacity. Ranking uses pickup time, distance and pharmacy ID. The patient chooses a synthetic location before seeing options. Prices are explicit simulation fixtures. Confirmation names the pharmacy and slot. The server recomputes eligibility under the write lock.
- The gateway records a requested event and a reserved hold. Pharmacy confirmation and readiness are distinct operator actions. A quarantine cancels each affected hold once, preserves its history, releases inventory and slot capacity, calculates alternatives and notifies the patient. No available alternative creates an escalation for staff. Replenishment replaces affected demand, with a one-unit demo stocking minimum. Supplier approval reserves quantity and leaves the pharmacy lot quarantined.
- Search and reservation rules live in the framework-free domain. The typed hold-cancellation operation is shared by disruption recovery. The application gateway, role-specific status projection and notification writer form the service boundary. Pharmacy and supplier effects are local simulation writes. A real external booking cannot share this transaction.

```mermaid
stateDiagram-v2
  [*] --> Scheduled
  Scheduled --> InSession: recording consent
  InSession --> Review: finalize and extract
  Review --> Review: retry or edit
  Review --> Approved: clinician approval
  Approved --> Options: patient location
  Options --> Reserved: confirm and recheck stock
  Reserved --> PharmacyConfirmed
  PharmacyConfirmed --> ReadyForPickup
  Reserved --> Disrupted: quarantine
  PharmacyConfirmed --> Disrupted: quarantine
  ReadyForPickup --> Disrupted: quarantine
  Disrupted --> Options: alternative available
  Disrupted --> Escalated: no eligible option
  Escalated --> Options: eligible location selected
```

## Independent scale paths

| Component | Current implementation | Next step if measured demand warrants it |
| --- | --- | --- |
| Role interfaces | Static React bundle and small role projections | Serve content from a CDN. Add event subscriptions to reduce frequent unchanged reads. |
| API | Stateless workspace handlers, optimistic revisions and SQLite WAL | Introduce authenticated tenancy, a load balancer and multiple API replicas over shared PostgreSQL. Today SQLite serializes writers. |
| Transcription | Optional local subprocess, bounded input and runtime | Queue short-lived audio jobs with admission limits, a retention policy and independently sized CPU/GPU workers. |
| Extraction | Optional local Ollama call outside the database transaction | Add bounded queues, backpressure and model replicas. Measure batching, accuracy and latency per model before choosing larger hardware. Approved fulfillment can continue through inference outages. |
| Inventory and booking | One transactional aggregate and deterministic domain functions | Normalize lots, slots and reservations. Index lookup predicates, pool connections, lock authoritative rows and constrain idempotency in the database. Keep availability checks on the write path. |
| Recovery and notifications | Atomic local events and polling | Add a transactional outbox, idempotent consumers, delivery monitoring and replay. Real partner calls need reconciliation and compensating cancellation. |
| Reporting and replenishment | Current workspace projections and operator approval | Offload historical reads to replicas. Measure lag and keep authoritative supplier allocation on the primary. |

A production pilot would require partner integration rights, real identity and ownership controls, privacy and clinical validation, operational monitoring and applicable regulatory review. This repository has no Supabase connection or production capacity claim. Its measured scope is documented in [Evaluation](EVALUATION.md).

## Bounded orchestration activity

The workspace aggregate now stores `agent_trace`, an append-only list of committed steps. Approval and location search record real events. Reservation records canonical selection, exact holds, simulated pickup and portal notification only inside the successful workspace transaction. A failure rolls the trace back with inventory. Quarantine, eligible alternatives and replenishment append their actual events. The patient projection strips details and excludes internal supplier and unrelated lot-quarantine entries; clinician receives no agent trace. Operators see the full trace. No second LLM or extra service is required.
