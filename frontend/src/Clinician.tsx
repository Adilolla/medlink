import { useEffect, useRef, useState } from "react";
import {
  AudioLines,
  CircleCheck,
  ClipboardCheck,
  FileText,
  LoaderCircle,
  LockKeyhole,
  MessageSquareText,
  NotebookPen,
  Pause,
  PencilLine,
  Play,
  Plus,
  RotateCw,
  ShieldCheck,
  Settings2,
  Sparkles,
  Video,
  Mic,
  MicOff,
  VideoOff,
  X,
  PhoneOff,
} from "lucide-react";
import { Action, Bundle, DraftItem, Item, State } from "./api";
import { useCallMedia, StreamVideo } from "./CallMedia";
import { captureSpeech } from "./LiveSpeech";
import { Card, DrugIcon, Empty, Tag, stamp, time } from "./ui";

type Props = {
  state: State;
  bundle: Bundle;
  act: Action;
  busy: boolean;
  audio: (file: File) => Promise<{ transcript: string }>;
};
type Edit = Omit<Item, "quantity"> & { quantity: string };
const edit = (d: DraftItem): Edit => ({
  product_id: d.productId,
  quantity: d.quantity?.toString() ?? "",
  explicit_instructions: d.explicitInstructions,
  dose: "",
  strength: d.strength,
  form: d.form,
});

export function Clinician({ state, bundle, act, busy, audio }: Props) {
  const visit = state.consultation!,
    replay = state.replay!;
  const [consent, setConsent] = useState(false);
  const [mode, setMode] = useState<"live" | "replay" | "paste" | "audio">(
    (visit.mode as "live" | "replay" | "paste" | "audio") ?? "live",
  );
  const [input, setInput] = useState(
    visit.segments.map((r) => r.speaker + ": " + r.text).join("\n"),
  );
  const [audioBusy, setAudioBusy] = useState(false),
    [localError, setError] = useState("");
  const [position, setPosition] = useState(0),
    [playing, setPlaying] = useState(false),
    [duration, setDuration] = useState(0);
  const player = useRef<HTMLAudioElement>(null);
  const [assistantOpen, setAssistantOpen] = useState(true);
  const [callSettings, setCallSettings] = useState(false);
  const [ending, setEnding] = useState(false);
  const [assistantTab, setAssistantTab] = useState<"transcript" | "treatment">(visit.phase === "review" || visit.phase === "approved" ? "treatment" : "transcript");
  const [highlight, setHighlight] = useState<number | null>(null);
  const scheduled = visit.phase === "scheduled",
    live = visit.phase === "in session",
    review = visit.phase === "review",
    approved = visit.phase === "approved";
  const media = useCallMedia(bundle, "clinician", ending || review || approved);
  const webcamMode = mode === "live";
  const [cameraEnded, setCameraEnded] = useState(false);
  const captureAbort = useRef<AbortController | null>(null);
  const [capturing, setCapturing] = useState<"Clinician" | "Patient" | null>(null);
  useEffect(() => () => captureAbort.current?.abort(), []);
  async function joinCamera() {
    if (await media.start()) player.current?.pause();
  }
  useEffect(() => {
    if (review || approved) { setAssistantTab("treatment"); setAssistantOpen(true); }
  }, [review, approved]);
  useEffect(() => {
    if (assistantTab === "transcript" && highlight !== null) {
      document.getElementById("segment-" + highlight)?.scrollIntoView({ block: "nearest" });
    }
  }, [assistantTab, highlight]);
  const rows =
    live && mode === "replay"
      ? replay.filter((row) => position >= (row.at ?? 0))
      : visit.segments;
  async function begin() {
    setError("");
    if (webcamMode && !media.local && !(await media.start())) return;
    if (await act("consultation/start", { consent, mode })) {
      setCallSettings(mode === "paste" || mode === "audio");
      if (mode === "replay") await player.current?.play().catch(() => setError("Press Play to start the recording."));
    } else if (webcamMode) media.stop();
  }
  async function finish() {
    player.current?.pause();
    media.stop();
    if (webcamMode && live) {
      setCameraEnded(true);
      if (input.trim().length < 20) { setAssistantOpen(true); setAssistantTab("transcript"); setError("Call ended. Add speaker-labelled demo notes in the assistant, then review treatment."); return; }
    }
    setAssistantOpen(true);
    setAssistantTab("treatment");
    setError("");
    setCallSettings(false);
    setEnding(true);
    try {
      const ok = await act("consultation/finalize", { mode, transcript: input });
      if (!ok && live && mode !== "replay") { setAssistantTab("transcript"); if (!webcamMode) setCallSettings(true); }
    } finally {
      setEnding(false);
    }
  }
  async function transcribe(file: File) {
    setAudioBusy(true);
    setError("");
    try {
      const result = await audio(file);
      setInput(result.transcript);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setAudioBusy(false);
    }
  }
  async function capture(speaker: "Clinician" | "Patient") {
    if (!live || audioBusy || captureAbort.current || cameraEnded) return;
    const stream = speaker === "Clinician" ? media.local : media.remote;
    if (!stream) return;
    const controller = new AbortController();
    captureAbort.current = controller; setAudioBusy(true); setCapturing(speaker); setError("");
    try {
      const file = await captureSpeech(stream, controller.signal);
      setCapturing(null);
      const result = await audio(file);
      if (!controller.signal.aborted) {
        const text = result.transcript.trim().replace(/\s+/g, " ");
        if (!text) throw new Error("No speech recognized. Enter notes or try again.");
        setInput(previous => [previous.trim(), speaker + ": " + text].filter(Boolean).join("\n"));
      }
    } catch (e) { if (!controller.signal.aborted) setError((e as Error).message); }
    finally { captureAbort.current = null; setCapturing(null); setAudioBusy(false); }
  }
  function evidence(quote: string) {
    const i = rows.findIndex((r) => r.text.includes(quote));
    if (i >= 0) {
      setHighlight(i);
      setAssistantTab("transcript");
    }
  }
  const provisional =
    live && mode === "replay"
      ? state.provisional?.filter((p) => position >= p.after)
      : [];
  return (
    <>
      <div className={"clinical-grid call-workspace glass-visit " + (assistantOpen ? "assistant-open" : "assistant-closed") + (review || approved ? " call-finished" : "") + (assistantTab === "treatment" && (review || ending) ? " review-popout" : "")}>
        <Card title="Telehealth visit" icon={Video} className="call-main" aside={
          <button className="assistant-toggle" aria-expanded={assistantOpen} aria-controls="clinical-assistant" onClick={() => setAssistantOpen(!assistantOpen)}>
            <Sparkles size={16} /> {assistantOpen ? "Hide assistant" : "Show assistant"}
          </button>
        }>
          <div className="call-stage">
            {media.remote ? <StreamVideo stream={media.remote} className="call-video-photo" label="Live patient camera"/> : webcamMode ? <div className="call-camera-wait"><Video size={38}/><b>{cameraEnded || review || approved ? "Call ended" : "Waiting for Alex Reed"}</b><small>{cameraEnded || review || approved ? "Review the consultation to complete the visit." : "Open the connected patient view and join with camera."}</small></div> : <img className="call-video-photo" src="/patient-demo.png" alt="Illustrative fictional patient portrait, not a live video feed" draggable={false} />}
            <div className="call-photo-shade" aria-hidden="true" />
            <div className="stage-top">
              <span><span className="dot" />{webcamMode ? (cameraEnded || review || approved ? "Camera call ended" : media.status) : live && !ending ? "Simulated call · in session" : "Simulated call"}</span>
              <Tag tone={approved ? "green" : live ? "teal" : "amber"}>{approved ? "Order approved" : live ? "In session" : review ? "Awaiting approval" : "Scheduled"}</Tag>
              {!review && !approved && !webcamMode && <small>{stamp(position)}</small>}
            </div>
            <div className="call-person"><span className="video-name">Alex Reed</span></div>
            <div className="clinician-inset" aria-label="Doctor self-view">
              {media.local ? <StreamVideo stream={media.local} muted label="Your camera"/> : webcamMode ? <span>Camera off</span> : <img src="/doctor-demo.png" alt="Illustrative fictional doctor self-view" draggable={false} />}<small>{webcamMode ? "You · Demo clinician" : "Dr. Morgan Lee · You"}</small>
            </div>
            {(ending || review || approved) && <div className="video-call-end" role="status"><PhoneOff size={17}/><span>{ending ? "Ending call…" : "Call ended"}</span></div>}
          </div>
          <audio
            ref={player}
            src="/consultation.mp3"
            preload="metadata"
            onTimeUpdate={(e) => setPosition(e.currentTarget.currentTime)}
            onLoadedMetadata={(e) => setDuration(e.currentTarget.duration)}
            onPlay={() => setPlaying(true)}
            onPause={() => setPlaying(false)}
            onEnded={() => setPlaying(false)}
          />
          {!review && !approved && !ending && (
            <div className="visit-controls">
              {(localError || media.error) && <p className="call-error" role="alert">{localError || media.error}</p>}
              {callSettings && (
                <div className="call-settings" id="call-settings">
                  <div className="call-settings-heading"><b>Call settings</b><button type="button" aria-label="Close call settings" onClick={() => setCallSettings(false)}><X size={16}/></button></div>
                  <label className="field">
                    <span>Consultation source</span>
                    <select value={mode} disabled={live || busy || audioBusy || !!media.local} onChange={(e) => { player.current?.pause(); setMode(e.target.value as typeof mode); setError(""); }}>
                      <option value="live">Live video call (default)</option>
                      <option value="replay">Recorded demo call</option>
                      <option value="paste">Paste transcript</option>
                      <option value="audio">Local audio transcription</option>
                    </select>
                  </label>
                  {live && mode !== "replay" && !webcamMode && <>
                    {mode === "audio" && <label className="field"><span>Synthetic WAV · mono, 16 kHz PCM</span><input type="file" accept=".wav" disabled={audioBusy || busy} onChange={(e) => { const file = e.target.files?.[0]; if (file) void transcribe(file); }}/></label>}
                    <label className="field"><span>{audioBusy ? "Transcribing locally…" : mode === "audio" ? "Review text and add speaker labels" : "Speaker-labelled transcript"}</span><textarea value={input} disabled={audioBusy || busy} placeholder={"Clinician: …\nPatient: …"} onChange={(e) => setInput(e.target.value)}/></label>
                  </>}
                </div>
              )}
              {webcamMode && !review && !approved && <small className="live-transcript-note">Live camera · no automatic recording. Unmute to speak; capture optional local speech clips in the assistant.</small>}
              {scheduled && <label className="call-consent"><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)}/> <span>Confirm demo patient consent</span></label>}
              <div className="video-toolbar" aria-label="Call controls">
                <button className="video-control" aria-label={media.local ? "Turn camera off" : "Join with camera and microphone"} title={media.local ? "Turn camera off" : "Join with camera and microphone (muted initially)"} disabled={media.starting || audioBusy || cameraEnded || !webcamMode || (scheduled && !consent)} onClick={() => media.local ? media.stop() : void joinCamera()}>{media.local ? <Video size={19}/> : <VideoOff size={19}/>}</button>
                {media.local && <button className="video-control" aria-label={media.mic ? "Mute microphone" : "Unmute microphone"} disabled={!!capturing} onClick={media.toggleMic}>{media.mic ? <Mic size={19}/> : <MicOff size={19}/>}</button>}
                <button className="video-control" aria-label="Call settings" aria-expanded={callSettings} aria-controls="call-settings" onClick={() => setCallSettings(!callSettings)} title="Call settings"><Settings2 size={19}/></button>
                {scheduled ? <button className="join-call" disabled={!consent || busy || media.starting} onClick={begin}><Video size={18}/> Start consultation</button> : live && <>
                  {mode === "replay" && <><button className="video-control" aria-label={playing ? "Pause playback" : "Play recording"} title={playing ? "Pause recording" : "Play recording"} disabled={!visit.consent || busy} onClick={() => playing ? player.current?.pause() : void player.current?.play().catch(() => setError("Audio playback unavailable."))}>{playing ? <Pause size={18}/> : <Play size={18}/>}</button><input className="call-seek" aria-label="Recording position" type="range" min={0} max={duration || 1} step=".1" value={position} disabled={!visit.consent || busy} onChange={(e) => { if (player.current) player.current.currentTime = +e.target.value; }}/></>}
                  <button className="hang-up" aria-label={cameraEnded ? "Review treatment" : "End consultation"} title={cameraEnded ? "Review treatment" : "End consultation"} disabled={busy || audioBusy || (mode !== "replay" && input.trim().length < 20 && (!webcamMode || cameraEnded))} onClick={finish}><PhoneOff size={21}/><span>{cameraEnded ? "Review treatment" : "End call"}</span></button>
                </>}
              </div>
            </div>
          )}
        </Card>
        <aside id="clinical-assistant" className="clinical-assistant" aria-label="Consultation assistant" hidden={!assistantOpen}>
        <div className="assistant-heading"><span className="glass-assistant-icon"><Sparkles size={19}/></span><div className="assistant-title"><strong>Care assistant</strong><small>Private to the clinician</small></div><button className="assistant-close" aria-label="Close care assistant" onClick={() => setAssistantOpen(false)}><X size={17}/></button></div>
        <div className="assistant-tabs" aria-label="Assistant view">
          <button aria-pressed={assistantTab === "transcript"} onClick={() => setAssistantTab("transcript")}><MessageSquareText size={15}/> Transcript</button>
          <button aria-pressed={assistantTab === "treatment"} onClick={() => setAssistantTab("treatment")}><ClipboardCheck size={15}/> Treatment {review && <span className="review-ready-dot" aria-label="Review ready"/>}</button>
        </div>
        <div className="assistant-pane" hidden={assistantTab !== "transcript"}>
        <Card
          title="Transcript"
          icon={MessageSquareText}
          aside={<span className="count">{rows.length}</span>}
        >
          <div className="panel-meta">
            <span className="dot" />
            {webcamMode ? "Live call · clinician-entered notes" : mode === "replay"
              ? "Timestamped fixture replay"
              : mode === "audio"
                ? "Audio transcript · clinician-reviewed text"
                : "Pasted transcript"}
          </div>
          {webcamMode && live && <div className="live-notes">
            <label className="field"><span>Speaker-labelled transcript</span><textarea value={input} disabled={busy || audioBusy} placeholder={"Clinician: …\nPatient: …"} onChange={e => setInput(e.target.value)}/></label>
            <small>Use fictional dialogue only. Review and correct all speech-to-text before submitting. Local Whisper is optional; notes work without it.</small>
            {!cameraEnded && <div className="speech-capture-controls">
              <button type="button" className="secondary" disabled={audioBusy || busy || !media.local || !media.mic} onClick={() => void capture("Clinician")}>Capture my speech (10s)</button>
              <button type="button" className="secondary" disabled={audioBusy || busy || !media.remote} onClick={() => void capture("Patient")}>Capture patient speech (10s)</button>
              {capturing && <><small role="status">Capturing {capturing.toLowerCase()} audio — speak now.</small><button type="button" className="secondary" onClick={() => captureAbort.current?.abort()}>Cancel capture</button></>}
              {audioBusy && !capturing && <small role="status">Transcribing clip locally…</small>}
            </div>}
            {cameraEnded && <button className="primary" disabled={busy || audioBusy || input.trim().length < 20} onClick={finish}>Prepare treatment review</button>}
          </div>}
          {rows.length ? (
            <div className="transcript">
              {rows.map((r, i) => (
                <article
                  key={i}
                  id={"segment-" + i}
                  className={highlight === i ? "highlight" : ""}
                >
                  <header>
                    <span
                      className={
                        "speaker " + (r.speaker === "Patient" ? "patient" : "")
                      }
                    >
                      {r.speaker === "Patient" ? "AR" : "ML"}
                    </span>
                    <strong>
                      {r.speaker === "Clinician"
                        ? webcamMode ? "You · Demo clinician" : "Dr. Morgan Lee"
                        : r.speaker === "Patient"
                          ? "Alex Reed"
                          : r.speaker}
                    </strong>
                    <time>{r.at === null ? "" : stamp(r.at)}</time>
                  </header>
                  <p>{r.text}</p>
                </article>
              ))}
            </div>
          ) : (
            <Empty icon={AudioLines} title="Awaiting transcript">
              {live
                ? "Finish the visit to extract the submitted consultation."
                : webcamMode ? "Start the live visit to enter speaker-labelled notes." : "Start the consultation to follow the speaker-labelled replay."}
            </Empty>
          )}
          <div className="provider">
            <Sparkles size={16} />
            <div>
              <b>
                {visit.provider === "ollama"
                  ? "Qwen · " + visit.model
                  : visit.provider
                    ? "Deterministic fallback"
                    : "Treatment extraction"}
              </b>
              <small>
                {visit.provider
                  ? "Final transcript processed"
                  : "Runs when the consultation ends"}
              </small>
            </div>
            {review && (
              <button
                className="icon-btn"
                title="Retry extraction"
                aria-label="Retry extraction"
                onClick={finish}
                disabled={busy}
              >
                <RotateCw size={15} />
              </button>
            )}
          </div>
        </Card>
        </div>
        <div className="assistant-pane treatment-pane" hidden={assistantTab !== "treatment"}>
        <Card title="Treatment review" icon={ClipboardCheck} className="treatment-popout-card">
          {approved ? (
            <div className="card-body">
              <Tag tone="green">
                <CircleCheck size={13} />
                Clinician approved
              </Tag>
              {state.order?.items.map((i) => (
                <div className="med-summary" key={i.product_id}>
                  <DrugIcon product={i.product_id} />
                  <div>
                    <b>{state.catalog[i.product_id]}</b>
                    <small>{i.explicit_instructions}</small>
                  </div>
                </div>
              ))}
              <div className="consent confirmed">
                <ShieldCheck size={17} />
                <div>
                  <b>{state.approval?.by}</b>
                  <small>
                    Version {state.approval?.version} ·{" "}
                    {time(state.approval!.at)} UTC
                  </small>
                </div>
              </div>
            </div>
          ) : provisional?.length ? (
            <div className="card-body">
              <Tag tone="amber">Provisional replay preview</Tag>
              {provisional.map((p) => (
                <div className="med-summary" key={p.product}>
                  <DrugIcon product={p.product} />
                  <b>{state.catalog[p.product]}</b>
                </div>
              ))}
              <p className="hint">
                Finish the consultation for final extraction and physician
                review.
              </p>
            </div>
          ) : review ? (
            <Review
              key={visit.ended_at ?? JSON.stringify(visit.draft)}
              state={state}
              act={act}
              busy={busy}
              evidence={evidence}
            />
          ) : (
            <>
              <div className="panel-meta">
                <LockKeyhole size={13} />
                Clinician authorization required
              </div>
              <Empty icon={ending ? LoaderCircle : NotebookPen} title={ending ? "Preparing treatment draft" : "Awaiting treatment draft"}>
                {ending ? "Processing the consultation. Your review will appear here when it is ready." : "End the consultation to review proposed items and their transcript evidence."}
              </Empty>
              <div className="provider">
                <ShieldCheck size={17} />
                <small>Patient fulfillment opens after your approval.</small>
              </div>
            </>
          )}
        </Card>
        </div>
        </aside>
      </div>
      {approved && (
        <div
          className={
            "fulfillment-update " +
            (state.booking?.stage === "Disrupted" ? "incident" : "")
          }
        >
          <ShieldCheck size={18} />
          <div>
            <b>Patient fulfillment</b>
            <small>
              {state.booking
                ? state.booking.stage +
                  " · " +
                  state.booking.pharmacy.toLowerCase() +
                  " Pharmacy"
                : "Awaiting patient pickup selection"}
            </small>
          </div>
          <span>{state.timeline[state.timeline.length - 1]?.message}</span>
        </div>
      )}
    </>
  );
}

function Review({
  state,
  act,
  busy,
  evidence,
}: {
  state: State;
  act: Action;
  busy: boolean;
  evidence: (q: string) => void;
}) {
  const draft = state.consultation!.draft;
  const [items, setItems] = useState<Edit[]>(() => draft.map(edit));
  const [open, setOpen] = useState<string | null>(null);
  const valid =
    items.length > 0 &&
    items.every(
      (i) =>
        i.explicit_instructions.trim() &&
        Number.isInteger(+i.quantity) &&
        +i.quantity >= 1 &&
        +i.quantity <= 10,
    );
  function modify(id: string, key: keyof Edit, value: string) {
    setItems((prev) =>
      prev.map((i) => (i.product_id === id ? { ...i, [key]: value } : i)),
    );
  }
  return (
    <div className="review">
      <div className="panel-meta">
        <span className="dot amber-dot" />
        Draft · {state.consultation!.provider === "ollama" ? "Qwen extraction" : state.consultation!.provider ? "Deterministic fallback" : "Review required"}
      </div>
      <div className="review-scroll">
      {!items.length && (
        <p className="inset muted">
          No selected treatments. Choose a catalog item for manual entry.
        </p>
      )}
      {items.map((item) => {
        const d = draft.find((i) => i.productId === item.product_id);
        return (
          <div className="review-item" key={item.product_id}>
            <div className="drug-head">
              <span className="drug-icon">
                <DrugIcon product={item.product_id} />
              </span>
              <div>
                <small>
                  {item.product_id.startsWith("VAC")
                    ? "VACCINE · APPOINTMENT"
                    : "MEDICATION"}
                </small>
                <b>{state.catalog[item.product_id]}</b>
              </div>
            </div>
            <dl className="drug-details">
              <div>
                <dt>Quantity</dt>
                <dd>{item.quantity || "Required"}</dd>
              </div>
              <div>
                <dt>Strength / form</dt>
                <dd>
                  {[item.strength, item.form].filter(Boolean).join(" · ") ||
                    "Unspecified"}
                </dd>
              </div>
            </dl>
            <button
              className="text-btn"
              onClick={() =>
                setOpen(open === item.product_id ? null : item.product_id)
              }
            >
              <PencilLine size={13} />
              {open === item.product_id ? "Close editor" : "Edit treatment"}
            </button>
            {d && (
              <button
                className="text-btn evidence"
                onClick={() => evidence(d.evidenceQuote)}
              >
                <FileText size={13} />
                View evidence
              </button>
            )}
            <button className="text-btn red" onClick={() => setItems(prev => prev.filter(i => i.product_id !== item.product_id))} aria-label={"Remove " + state.catalog[item.product_id]}><X size={13}/> Remove</button>
            {open === item.product_id && (
              <div className="editor">
                {(
                  [
                    ["quantity", "Quantity"],
                    ["strength", "Strength"],
                    ["dose", "Dose"],
                    ["form", "Form"],
                    ["explicit_instructions", "Treatment instructions"],
                  ] as const
                ).map(([key, label]) => (
                  <label className="field" key={key}>
                    <span>{label}</span>
                    <input
                      type={key === "quantity" ? "number" : "text"}
                      min={1}
                      max={10}
                      placeholder="Unspecified"
                      value={item[key]}
                      onChange={(e) =>
                        modify(item.product_id, key, e.target.value)
                      }
                    />
                  </label>
                ))}

              </div>
            )}
          </div>
        );
      })}
      {Object.keys(state.catalog)
        .filter((id) => !items.some((i) => i.product_id === id))
        .map((id) => (
          <button
            className="add-item"
            key={id}
            onClick={() => {
              setItems([
                ...items,
                {
                  product_id: id,
                  quantity: "",
                  dose: "",
                  strength: "",
                  form: "",
                  explicit_instructions: "",
                },
              ]);
              setOpen(id);
            }}
          >
            <Plus size={14} />
            Add {state.catalog[id]}
          </button>
        ))}
      {state.consultation!.mentions?.some(
        (m) => m.label !== "Explicit intent",
      ) && (
        <details className="mention">
          <summary>Other catalog mentions</summary>
          {state
            .consultation!.mentions!.filter(
              (m) => m.label !== "Explicit intent",
            )
            .map((m, i) => (
              <p key={i}>
                <b>{m.label}</b> · {m.quote}
              </p>
            ))}
        </details>
      )}
      </div>
      <div className="approve">
        {!valid && (
          <small>
            Each treatment needs instructions and a quantity from 1 to 10.
          </small>
        )}
        <button
          className="primary wide"
          disabled={!valid || busy}
          onClick={() =>
            act("orders/O-001/approve", {
              items: items.map((i) => ({ ...i, quantity: Number(i.quantity) })),
            })
          }
        >
          <ShieldCheck size={16} />
          Approve treatment order
        </button>
        <p className="approval-hint">Sends the approved treatment to the connected patient portal.</p>
      </div>
    </div>
  );
}
