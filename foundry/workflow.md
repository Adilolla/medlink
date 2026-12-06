# Reduced-scope Workshop workflow

The reduced submission has one Workshop application with three role-labelled workflow sections. The local `LocalMedLinkWorkflow` adapter is only for deterministic tests; in Foundry, replace each method boundary with the corresponding Action and use shared Ontology objects as the source of truth.

```mermaid
sequenceDiagram
  participant C as Clinician
  participant A as AIP Logic
  participant O as Ontology
  participant P as Patient
  participant F as Pharmacy
  participant S as Supply operator
  C->>A: synthetic transcript
  A->>O: draft order with evidence
  C->>O: ApproveTreatmentOrder
  P->>O: choose exact option
  O->>O: ReserveTreatment: lot + slot
  F->>O: QuarantineLot
  O->>P: affected reservation + alternatives
  P->>O: ApproveRecoveryReservation
  S->>O: ApproveReplenishment
```

Required visible state: draft/approved/reserved/needs-rebook, lot quarantine, historical disrupted reservation, new recovery reservation, supplier reserved quantity, and audit timeline. Label external pharmacy and supplier systems as simulated.
