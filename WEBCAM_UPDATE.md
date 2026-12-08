# Webcam and floating treatment review

The existing recorded demonstration remains the default. Live camera mode is optional and separate from recorded transcript replay. The clinician sees the patient's remote WebRTC stream as the primary video and their own mirrored self-view. The patient sees the doctor as the main stream and their own mirrored self-view. Both participants must opt in to camera/microphone access; microphones start muted. In a live camera visit, start the consultation with Doctor confirmation and use Allow local transcription on the Patient screen. Once both participants connect and consent, the Doctor browser buffers the two audio channels for up to two minutes. Each participant must unmute for their speech to be captured. End call stops media, runs local whisper.cpp and opens the extracted draft for clinician approval. For unavailable or silent audio, use the speaker-labelled transcript field. The original recorded demo still demonstrates the full extraction and fulfillment flow.

## Local use

1. Stop the previous server, extract this update into the existing MedLink directory, and run `bash START.command`.
2. Use the demo URL printed by the server. Click Start demo and open both role links from that same visit.
3. For the existing recorded demonstration, leave webcams off and use the usual consent/start/end call workflow.
4. To try real webcam streaming, click the doctor's camera button before starting the visit and click Join with camera in the patient window. Grant browser permission. The camera may be unavailable to both windows on some devices; try separate browser profiles or a supported local testing setup. Mics start muted; use headphones if unmuting.
5. Start the visit with consent. Enter a fictional speaker-labelled transcript in call settings; when ending the call, the camera stops and the treatment review opens once extraction completes. If no transcript has been entered, end the call first, enter the transcript, and select Review treatment. The doctor approves the draft and the patient chooses pickup as before.

The call uses direct WebRTC with role-authenticated FastAPI signaling and a bounded, expiring in-process signaling store. No media is uploaded or stored by the signaling API. It is intended for the single-process localhost synthetic demo, not production telemedicine. Cross-network use requires a secure deployment, proper authentication/consent/privacy controls and a STUN/TURN strategy. Do not enter real medical information.

The review card has a separate stronger background, border, shadow and sticky approval controls above the translucent assistant. No clinical approval boundary was changed.

The camera test runs with synthetic media by default. With `MEDLINK_REAL_MEDIA=1 npm test --prefix frontend -- camera.spec.ts`, it opens installed Chrome with physical media in two contexts. The real-device run on December 7, 2026 verified decoded self-view and remote video, mute/unmute on both microphone tracks, and release of all local tracks when the Doctor ends the call. The Patient view stays closed while the Doctor adds a fictional transcript for review. The camera-only test leaves transcription disabled. Set `MEDLINK_TEST_SPEECH_WAV` to an absolute synthetic speech fixture path to run the separate consent and local Whisper browser test. Audio files used for inference are temporary.

For live calls, Whisper prefers the cached English small model at `~/.cache/medlink/ggml-small.en.bin`, with the English base model as the default fallback. Set `MEDLINK_WHISPER_LIVE_MODEL` to override the live model path. The audio upload model continues to use `MEDLINK_WHISPER_MODEL` or the cached base model.
