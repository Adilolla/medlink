# MedLink — fresh standalone project

This archive contains the complete call-first MedLink source, not a patch. No existing project, Git history, database, or `.env` is required. The demo is synthetic and local-only.

## macOS startup

1. Extract this ZIP and open the **MedLink** folder in VS Code.
2. In its terminal run:

   ```bash
   bash START.command
   ```

3. Wait for `MedLink is ready` and open the printed URL (normally http://127.0.0.1:5180/demo). It opens the default browser automatically if supported. If 5180 is busy, the launcher chooses a nearby free port and prints the actual link.
4. Click **Start demo** then **Open Clinician** and **Open Patient**. These links use the same synthetic workspace. Use the secondary demo controls for pharmacy and supply-chain recovery.
5. Stop with Ctrl+C in the terminal.

Requirements: Python 3.11+, Node.js 20+ with npm, internet access to install packages on the first run. The script creates a private Python environment, installs the locked frontend dependencies, compiles the actual frontend and serves the build and API from **one local address**. Do not open `frontend/index.html` directly. Old ports 5173/5174 are not used. If startup fails, keep the terminal open and copy the first error; the demo URL is not available until startup completes.

Optional AI: if Ollama is running with `qwen2.5:3b`, MedLink can use genuine local extraction. Otherwise a labeled deterministic fallback is available. No cloud account or paid API is required. The default demo uses live WebRTC camera and microphone. The recorded demo is available in Call settings. Optional short local Whisper speech clips and editable speaker-labelled notes are described in WEBCAM_UPDATE.md; continuous automatic transcription is not implemented. No real patient data or pharmacy bookings.

## Manual equivalent

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci --prefix frontend
npm run build --prefix frontend
.venv/bin/python -m scripts.start_local
```

## Verify

```bash
.venv/bin/python -m pytest -q
npm run build --prefix frontend
```

The final archive was assembled from the most recent available call-first source. Backend tests and static-serving routing were checked using the existing Python environment; a new frontend build and browser rendering could not be tested in the packaging environment because npm registry access is unavailable. Historical screenshots in `docs/screenshots` are not evidence of the new visual layout. The new launcher does not pretend a build succeeded: it stops and reports errors if dependencies or compilation fail.

For coding agents, read [MedLink_Low_Token_Handoff.md](MedLink_Low_Token_Handoff.md) first. The latest design references are in `medlink_ui_assets/latest/`.
