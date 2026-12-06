# Architecture and decisions

```mermaid
flowchart LR
  subgraph Foundry[Native Foundry target]
    D[CSV/Pipeline Builder] --> O[Ontology objects]
    O --> A[Actions + Functions]
    A --> W[Workshop operational views]
    T[Transcript] --> L[AIP Logic]
    L --> O
  end
  subgraph Local[Local verification]
    F[Fixtures] --> V[Pure domain functions]
    V --> U[unittest + benchmark]
  end
  Local -.same contracts.-> Foundry
```

Decisions:

1. Python standard library is the local canonical implementation to keep setup cost at zero and make tests reproducible. Foundry Functions should port these pure contracts without changing behavior.
2. Inventory, capacity, eligibility, ranking, and state transitions are deterministic. AIP only extracts explicit text and explains computed evidence.
3. One lot per item is used in P0. Multi-pharmacy partial fulfillment and substitutions are manual-review outcomes.
4. Idempotency keys are required on reservations and replenishment approval. Historical disrupted reservations remain visible.

Alternatives considered: a React-first app would risk a second source of truth; a hosted LLM would add cost and a non-native integration; an optimizer would add complexity before the exact-match workflow is proven.
