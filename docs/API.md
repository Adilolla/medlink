# Workspace API

Start the local server and open `/docs` for generated request schemas. `POST /api/workspaces` creates an isolated scenario and returns its ID and four demo role capabilities. Only the creating host receives the full bundle. Each following route uses `Authorization: Bearer <role capability>` and the workspace prefix `/api/workspaces/{id}`.

| Method and suffix | Role | Contract |
| --- | --- | --- |
| GET (workspace root) | Any matching role | Revision and role-specific snapshot. Patient sees the approved order, options, booking and timeline. |
| POST /consultation/start | Clinician | Current version and `consent: true`. |
| POST /consultation/audio | Clinician | Raw mono 16 kHz 16-bit PCM WAV after consent. Returns actual local text for speaker review. |
| POST /consultation/recording-consent | Patient | Explicit permission for local live-call transcription on the current visit. |
| POST /consultation/live-audio | Clinician | After hang-up with both consents, submit up to two minutes of stereo 16 kHz PCM WAV (Doctor channel first). Local Whisper produces timestamped speaker turns and opens a private draft. |
| POST /consultation/finalize | Clinician | Version, mode (replay, paste or audio) and synthetic transcript for non-replay sources. Returns grounded draft, evidence and provider. |
| POST /orders/O-001/approve | Clinician | Version and selected items with product ID, quantity and explicit instructions. Dose, strength and form are optional. |
| POST /location | Patient | Version and one supported synthetic district. Returns ranked current options. |
| POST /orders/O-001/reserve | Patient | Version, pharmacy, slot or null, request key and explicit confirmation. |
| POST /booking/stage | Pharmacy | Version and next stage, either Pharmacy confirmed or Ready for pickup. |
| POST /incidents | Pharmacy | Version and a current cold-chain lot ID. |
| POST /orders/O-001/recover | Patient | Same confirmation contract as reserve. Requires an affected order and a new key. |
| POST /replenishments/approve | Operations | Version and the lot associated with the open proposal. Quantity and available supplier stock are resolved on the server. |

An unknown scope or cross-workspace capability returns 403. Stale revisions, unavailable selections and conflicting idempotency keys return 409. Invalid payloads return 422. Active role clients reload on conflict and require another user decision. Booking retries with a matching key are safe after a lost response.

The original `/api/state`, `/api/reset`, `/api/extract`, `/api/orders/…`, `/api/disruptions/refrigeration` and `/api/replenishment/approve` remain available to local legacy clients with their original payloads. Bootstrap and legacy operations require a local connection and local host. Browser requests with foreign origins are refused. Bind both local servers to loopback for this synthetic demo.
