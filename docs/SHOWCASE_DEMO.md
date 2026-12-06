# 90-second Showcase Your Stuff demonstration

**0:00–0:12 — Problem.** Show the MedLink command center. “A treatment order is not the same thing as treatment access. MedLink closes the operational gap using only synthetic data.”

**0:12–0:28 — Consultation.** Open Consultation and run extraction. Show the structured vaccine and medication draft with exact transcript evidence. Edit one instruction if useful, then approve as the clinician. “AI creates a reviewable draft; a human authorizes the order.”

**0:28–0:45 — Fulfillment.** Open Fulfillment. Show North and Central as exact-match options with distance, time, lot, and appointment evidence. Reserve North. “The reservation changes the shared inventory and slot counts.”

**0:45–1:05 — Disruption recovery.** Open Pharmacy ops and quarantine `L-N-FLU`. Show the preserved disrupted reservation, released hold, and audit timeline. Return to Fulfillment and confirm Central as the patient-approved exact-match reroute. “No substitution or clinical decision is invented.”

**1:05–1:20 — Supply response.** Open Supply chain and approve the replenishment proposal. Show supplier stock reserved but not falsely received. “The same operational event produces an auditable upstream response.”

**1:20–1:30 — Engineering close.** Show the README architecture diagram and mention 10 passing backend tests, a passing production build, verified local Ollama extraction with `qwen2.5:3b`, and the synthetic benchmark result. State clearly: local open-source app, simulated external pharmacy/supplier systems, no real patient data.

## Recording checklist

- Start FastAPI and Vite from a clean scenario.
- Confirm the visible `ollama` provider label before calling the extraction live AI; if unavailable, keep the visible fallback label.
- Use the Reset scenario button before recording.
- Keep browser zoom at 100% and capture the Consultation, Fulfillment, Pharmacy ops, and Supply chain views.
