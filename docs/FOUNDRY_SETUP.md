# Native Foundry setup checklist

This workspace did not expose an authenticated Foundry enrollment, so no live object, Action, Workshop, or AIP result is claimed.

1. In the official developer enrollment, verify access to Ontology Manager, Pipeline Builder, Actions, Workshop, Functions, AIP Logic, and an enabled low-cost/open-weight model. Record actual limits and model name in this document.
2. Upload `data/seed/*.csv` as synthetic datasets. Build normalized Pipeline Builder outputs with stable IDs and ISO UTC timestamps.
3. Create the object types and links in `foundry/ontology.md`; enable editable properties needed by Actions.
4. Create the Actions in `foundry/actions.md`, using supported function-backed Actions where available. Configure server-side permissions and submission criteria.
5. Create an AIP Logic function using `foundry/aip/extract-prompt.md` and `extract-schema.json`. Pass only the transcript and approved catalog. Save native outputs for the 12 evaluation cases; do not call it successful until evidence quotes and invalid-output rejection are verified.
6. Build the four Workshop pages from `foundry/workshop.md`. Label demo role switching if RBAC is not configured.
7. Run the signature flow in `docs/DEMO.md` twice from a scenario copy. Capture actual IDs, timestamps, action logs, and limitations.

Never commit enrollment URLs containing secrets, tokens, private generated SDKs, or customer data. If the account cannot enable a model within the free allowance, stop live AIP work and document the blocker instead of purchasing compute.
