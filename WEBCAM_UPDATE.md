# Live consultation and treatment review

Live camera/microphone is now the default on the clinician screen. The prerecorded demonstration remains available in Call settings → Consultation source → Recorded demo call, before starting the visit. A live visit cannot silently substitute the fixture transcript.

1. Run `bash START.command`, open the printed `/demo` URL and start a fresh demo.
2. Open Doctor and Patient links from the same workspace, ideally on two separate devices/browsers if a local camera cannot be shared. The current direct WebRTC demo is designed for localhost; separate devices need a secure, reachable deployment.
3. Confirm synthetic patient consent on the Doctor screen and press Start consultation. Grant camera/microphone permissions. On Patient press Join with camera. Unmute each microphone to talk. Use headphones.
4. In the clinician's Transcript tab, enter speaker-labelled fictional dialogue or explicitly capture 10-second clips of your speech or the patient's speech. For the clip feature, install local whisper.cpp (`whisper-cli`) and provide the English model at `~/.cache/medlink/ggml-base.en.bin` or set `MEDLINK_WHISPER_MODEL`. No third-party speech service is used. Clips are sent only to the configured MedLink backend for local processing, and the existing temporary WAV is deleted after transcription. Confirm consent before capturing either speaker. Edit all recognized text; clips are not continuous speech recognition. Typed notes remain available if Whisper is absent.
5. End the call. If no transcript was entered, complete the notes and click Prepare treatment review. Explicitly approve the reviewed synthetic treatment; the patient then chooses a pharmacy and pickup.

This is a synthetic local demonstration, not production telehealth. No automatic recordings, real medical information, actual prescriptions or real pharmacy bookings. Direct WebRTC has no external ICE servers; cross-network use is not guaranteed and would require appropriate authentication, HTTPS and TURN.

Verification: 31 Python tests passed; the standalone audio utility type-checked, WAV encoding checked, and touched TS/TSX syntax checked. The frontend production build and Playwright/live hardware or Whisper tests were blocked in this environment by missing npm dependencies and local Whisper. Run `npm run build --prefix frontend` and `npm test --prefix frontend` on the Mac before recording or submitting.
