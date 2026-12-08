# 90-second Showcase Your Stuff demonstration

Use only the doctor and patient views on screen. The pharmacy and supply-chain workflows remain implemented as optional presenter tools; describe them rather than opening extra views.

- 0–10s: Explain the prescription-to-pickup gap. Introduce MedLink as the coordination layer between the doctor's decision and the patient's pickup.
- 10–35s: Start a consented fictional consultation replay in the doctor workspace. Show the transcript, end the call, and review and approve the extracted treatment. Label the replay as simulated.
- 35–60s: The patient portal receives the approved order. Select a demo district, compare eligible pharmacies, and confirm pickup. Show the booking status and committed agent activity. Explain that pharmacy confirmation, stock shortages, rerouting and replenishment are supported by the underlying workflows, without switching screens.
- 60–90s: Explain how Qwen extraction, clinician approval, deterministic matching/reservation, and persistence are loosely coupled. Describe scaling inference workers, APIs, and the database independently. If useful, cite the historical 20/20 versus 10/20 synthetic benchmark, not real-world outcomes or verified concurrent-user capacity.

## Recording checklist

1. Run `bash START.command`; visit `/demo`, click Start demo or Start fresh demo, and open Doctor and Patient from the same visit. Place the two browser windows side by side. Do not expose role credentials.
2. Verify that Ollama is running and the provider label identifies genuine model inference before saying Qwen processed the transcript. Otherwise disclose the fallback. The timestamped fixture replay is not live transcription.
3. Start a fresh visit before recording, verify both views synchronize, and keep the synthetic-data labels visible.
4. Run the frontend build and browser tests locally before recording. The two-view launcher update changes presentation only; previous screenshots and performance results are historical.
5. Optional: Demo controls in the host workspace still provide pharmacy and supply-chain links for testing, but they need not appear in the video.

## Simplified two-view demo
Open both role links from the same `/demo` visit (compare the short visit ID in each header). Start the call, then end it. The assistant switches to Treatment automatically. Review or remove items and use the fixed Approve treatment order footer. The patient sees consultation and review status, then approved items automatically, without refreshing. Choose location and confirm simulated pickup.

## Minimal call controls
Use the consent checkbox and Start consultation. The bottom floating toolbar supports playback and End call. Source selection and optional transcript/audio input are behind Call settings. Ending the call removes the toolbar, shows Call ended on the video, and opens treatment review. Approve treatment order; the connected patient portal then receives the approved items. Do not imply that the static portraits are a real video connection.
