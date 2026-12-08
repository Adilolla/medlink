# 90-second Showcase Your Stuff demonstration

Show one fictional visit from consultation to a saved simulated pickup. Use Doctor and Patient only. Keep pharmacy operations and recovery available in Demo controls for follow-up questions.

| Time | What to show | What to say |
| --- | --- | --- |
| 0–8s | Doctor and Patient linked to the same visit, cameras connected, microphones muted | “An approved treatment is only the first step. MedLink connects the doctor's decision to the patient's pickup. This visit is fictional.” |
| 8–25s | Patient selects **Allow local transcription**. Doctor confirms consent and selects **Start consultation**. Unmute one role at a time. End the call from Doctor. | Patient — “My pharmacy is near home.” Doctor — “I am ordering one dose of the influenza vaccine.” |
| 25–50s | Treatment review opens automatically. Select **View evidence** to show the Doctor's transcript line, then return to Treatment. Approve explicitly. Show the Patient view receiving the approved item. | “Whisper transcribes the two roles locally. Qwen proposes a draft from the transcript. The doctor checks its evidence and decides whether to approve.” |
| 50–70s | Patient selects **North district**, compares North and Central, selects **North Pharmacy**, then clicks **Confirm pickup**. Show the booking reference and simulated booking label. | “The patient chooses the pharmacy. Options are ranked by earliest pickup and then distance. At confirmation, MedLink rechecks stock and appointment capacity before reserving the pickup.” |
| 70–90s | Stay on the Patient reservation and fulfillment activity. | “This is a simulated reservation. Transcription, review and deterministic fulfillment have separate responsibilities. Inference workers can scale apart from the API and inventory store.” |

## Before recording

1. Run `bash START.command`. Confirm Ollama is available and local Whisper can use the cached English small model. Open **Doctor** and **Patient** from one fresh `/demo` session. Confirm their shared short visit ID. Keep role-link URLs and browser permission prompts outside the capture.
2. Grant camera and microphone access, join the call from Doctor and Patient, then leave both microphones muted before recording. Keep both views open and use a single readable active window at a time. Test the audio with headphones or mute remote playback on a one-Mac setup to avoid acoustic feedback.
3. Run a separate warm-up visit before the take. Confirm the draft has the intended fictional item and the **View evidence** link points to the Doctor turn. Start a fresh visit for the recording.
4. During transcription, explain the approval boundary while the assistant prepares review. If one line is misheard, enter the known fictional item in Doctor review and describe it as a manual correction. If you want to show automatic extraction and the live draft is empty, use a separate take with the bundled fictional replay and identify it as a replay. Describe extraction as Qwen only when the UI identifies Ollama.
5. End on the simulated booking label and reference. Keep healthcare data fictional. Keep outcomes, throughput and capacity claims limited to what the project measured.

## Timed hardware rehearsal

The run started after camera permissions and connection. Doctor hang-up landed at 23s, evidence-backed Qwen review at 32s, Patient receipt of the approved item at 44s, and the saved North Pharmacy reservation at 56s. Closing narration finished at 72s, leaving 18s to hold on the booking reference or absorb a longer inference pass.
