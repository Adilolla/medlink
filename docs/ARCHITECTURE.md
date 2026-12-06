# MedLink architecture

```mermaid
flowchart TD
  T[Synthetic consultation] --> UI[Consultation view]
  UI --> X[Optional Ollama extraction]
  X --> D[Reviewable draft]
  D --> H[Clinician approval]
  H --> O[(SQLite TreatmentOrder)]
  O --> M[Deterministic exact-match engine]
  M --> P[Patient selection]
  P --> R[Transactional reservation]
  R --> S[(SQLite inventory + appointment state)]
  S --> Q[Pharmacy quarantine action]
  Q --> C[Affected reservation recovery]
  C --> A[Patient-confirmed alternative]
  A --> N[Replenishment recommendation]
```

The app keeps a connected operational model: orders contain items, items map to products, pharmacies own lots and slots, reservations hold exact lots, disruptions reference quarantined lots, and replenishment proposals reference pharmacy/product/supplier. The workflow service is the only mutation boundary.

SQLite is the local source of truth; the service persists a JSON snapshot after each action and uses WAL mode. Critical decisions remain deterministic. Ollama output is validated against the catalog and transcript evidence before a draft is created.

The original Foundry-specific design was replaced because developer enrollment is unavailable. This architecture preserves connected entities, human approval, auditable state transitions, and disruption recovery without claiming unavailable platform resources.
