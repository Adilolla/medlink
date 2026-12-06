# Evaluation protocol

The local suite evaluates deterministic invariants and fail-closed extraction validation. The 12 AIP cases in `foundry/aip/eval-cases.json` are labeled synthetic contracts; native model precision/recall must be measured only after actual AIP outputs are captured. `scripts/benchmark.py` compares exact-match routing with a nearest-only baseline on identical synthetic orders and reports denominators and caveats. It does not establish clinical or real-world performance.
