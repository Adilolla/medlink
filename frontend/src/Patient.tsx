import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Activity,
  Bell,
  CalendarClock,
  Check,
  CheckCircle2,
  ChevronRight,
  Clock3,
  HeartPulse,
  MapPin,
  PackageCheck,
  ShieldCheck,
  Store,
  Video,
  VideoOff,
  Mic,
  MicOff,
  PhoneOff,
} from "lucide-react";
import { Action, Bundle, State } from "./api";
import { useCallMedia, StreamVideo } from "./CallMedia";
import { Alert, Card, DrugIcon, Empty, Tag, Timeline, time } from "./ui";

export type ViewProps = { state: State; act: Action; busy: boolean };
export function Patient({ state, bundle, act, busy }: ViewProps & { bundle: Bundle }) {
  const media = useCallMedia(bundle, "patient", !!state.camera_ended || state.visit_phase === "review" || state.visit_phase === "approved" || !!state.order);
  const [selection, setSelection] = useState<{
    id: string;
    version: number;
    key: string;
  } | null>(null);
  const reviewRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (selection) reviewRef.current?.focus();
  }, [selection]);
  const recovery = state.order?.status === "NEEDS_REBOOK",
    booked = state.order?.status === "RESERVED";
  const option = state.options?.find(
    (o) =>
      o.pharmacy_id === selection?.id && state.version === selection?.version,
  );
  return (
    <div className="patient-wrap">
      {!state.order && !state.camera_ended && state.visit_phase !== "review" && <section className="patient-call" aria-label="Telehealth camera call">
        <div className="patient-call-top"><b>Telehealth visit</b><span>{media.local ? media.status : "Camera off · optional"}</span></div>
        <div className="patient-call-stage">
          {media.remote ? <StreamVideo stream={media.remote} label="Live doctor camera" className="patient-call-video"/> : media.local ? <div className="call-camera-wait"><Video size={32}/><b>Waiting for your doctor</b></div> : <img className="patient-call-video" src="/doctor-demo.png" alt="Illustrative doctor portrait, not live video"/>}
          <span className="patient-call-name">Dr. Morgan Lee</span>
          <div className="patient-self-view">{media.local ? <StreamVideo stream={media.local} muted label="Your camera"/> : <img src="/patient-demo.png" alt="Illustrative patient portrait"/>}<small>You</small></div>
          <div className="patient-call-buttons">{media.local ? <><button aria-label={media.mic ? "Mute microphone" : "Unmute microphone"} onClick={media.toggleMic}>{media.mic ? <Mic/> : <MicOff/>}</button><button className="hang-up" onClick={media.stop}><PhoneOff size={17}/> Leave call</button></> : <button disabled={media.starting} onClick={() => void media.start()}><VideoOff size={17}/> {media.starting ? "Opening camera…" : "Join with camera"}</button>}</div>
        </div>
        <small>Microphone starts muted. The Doctor can transcribe up to two minutes of this fictional call locally if you agree.</small>
        {media.local && (state.patient_recording_consent
          ? <small role="status">You agreed to local transcription for this visit. Muted speech is excluded.</small>
          : <button disabled={busy} onClick={() => act("consultation/recording-consent")}>Allow local transcription</button>)}
        {media.error && <p role="alert">{media.error}</p>}
      </section>}
      <section className="patient-hero compact-patient-hero">
        <div className="patient-hero-top"><span><HeartPulse size={17}/> MEDLINK CARE</span><span className="patient-demo-label">Demo</span></div>
        <h1>{recovery ? "Choose a new pharmacy" : booked ? "Your pickup is booked" : state.order ? "Choose your pharmacy" : "Your appointment"}</h1>
        <p>{recovery ? "Your treatment has not changed." : booked ? "Your pickup details are below." : state.order ? "Your doctor approved your treatment. Pick a location that works for you." : "Hi Alex. Your treatment will appear as soon as your doctor approves it."}</p>
        <div className="patient-steps" aria-label="Care journey progress">{["Treatment", "Pharmacy", "Pickup"].map((label,i) => <div key={label} className={i < (booked ? 3 : state.order ? 1 : 0) ? "complete" : i === (state.order ? 1 : 0) ? "current" : ""}><span>{i < (booked ? 3 : state.order ? 1 : 0) ? <Check size={13}/> : i+1}</span>{label}</div>)}</div>
      </section>
      {recovery && (
        <Alert title="Pickup disrupted" icon={AlertTriangle} tone="disruption">
          Your pharmacy released the hold after a cold-storage incident. Review
          an alternative for your approved treatment.
        </Alert>
      )}
      <Card
        title="Your treatment"
        icon={HeartPulse}
        aside={state.order ? <Tag tone="green">Approved</Tag> : undefined}
      >
        {!state.order ? (
          <div role="status" aria-live="polite">
            <Empty icon={Clock3} title={(state.visit_phase === "review" || state.camera_ended) ? "Your doctor is reviewing treatment" : state.visit_phase === "in session" ? "Consultation in progress" : "Waiting for your clinician"}>
              No action needed yet. Keep this page open; your approved treatment will appear automatically.
            </Empty>
          </div>
        ) : (
          <div className="card-body">
            {state.order.items.map((i) => (
              <div className="med-summary" key={i.product_id}>
                <span className="drug-icon">
                  <DrugIcon product={i.product_id} />
                </span>
                <div>
                  <b>{state.catalog[i.product_id]}</b>
                  <small>
                    Quantity {i.quantity}
                    {i.strength ? " · " + i.strength : ""}
                    {i.form ? " · " + i.form : ""}
                  </small>
                  <details>
                    <summary>Instructions</summary>
                    <p>{i.explicit_instructions}</p>
                    <small>Dose: {i.dose || "Unspecified"}</small>
                  </details>
                </div>
              </div>
            ))}
            <div className="verified">
              <ShieldCheck size={15} />
              Approved by {state.approval?.by}
            </div>
          </div>
        )}
      </Card>
      {!state.order && <div className="patient-next-steps"><h2>What happens next?</h2><div><span>1</span><p><b>Your doctor approves treatment</b><small>Nothing to fill out on your side.</small></p></div><div><span>2</span><p><b>Choose a pharmacy</b><small>Compare availability and pickup times.</small></p></div><div><span>3</span><p><b>Confirm pickup</b><small>MedLink coordinates your simulated reservation.</small></p></div></div>}
      {state.order && !booked && (
        <Card
          title={recovery ? "Alternative pharmacies" : "Choose a pharmacy"}
          icon={MapPin}
        >
          <div className="card-body">
            <label className="field">
              <span>Demo pickup location</span>
              <select
                value={state.location ?? ""}
                disabled={busy}
                onChange={(e) => act("location", { location: e.target.value })}
              >
                <option value="" disabled>
                  Select a demo location
                </option>
                {state.locations?.map((l) => (
                  <option key={l}>{l}</option>
                ))}
              </select>
            </label>
            {state.location && (
              <>
                <p className="hint">
                  Ranked by earliest pickup, then straight-line distance. All
                  times use the demo clock (UTC).
                </p>
                {state.options?.length ? (
                  state.options.map((o, i) => (
                    <div
                      className={
                        "pharmacy-option " +
                        (option?.pharmacy_id === o.pharmacy_id
                          ? "selected"
                          : "")
                      }
                      key={o.pharmacy_id}
                    >
                      <div className="option-head">
                        <span className="tile">
                          <Store size={18} />
                        </span>
                        <div>
                          <h3>{o.name}</h3>
                          <small>{o.distance_km.toFixed(1)} km away</small>
                        </div>
                        {i === 0 && <Tag tone="teal">Earliest</Tag>}
                      </div>
                      <div className="option-facts">
                        <span>
                          <CheckCircle2 />
                          All items available
                        </span>
                        <span>
                          <CalendarClock />
                          {time(o.fulfillment_at)}
                          {o.window_end
                            ? " – " + time(o.window_end)
                            : " pickup"}
                        </span>
                        <span>
                          <Clock3 />
                          Stock checked {time(o.checked_at)} UTC
                        </span>
                      </div>
                      <div className="choice">
                        <small>
                          {o.estimate === null
                            ? "Cost unavailable"
                            : "$" + o.estimate + " demo estimate"}
                        </small>
                        <button
                          className="secondary"
                          disabled={busy}
                          onClick={() =>
                            setSelection({
                              id: o.pharmacy_id,
                              version: state.version,
                              key: crypto.randomUUID().slice(0, 12),
                            })
                          }
                        >
                          Select {o.pharmacy_id.toLowerCase()}
                          <ChevronRight size={14} />
                        </button>
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="notice warn">
                    <Bell size={18} />
                    <div>
                      <b>No eligible pharmacy</b>
                      <small>
                        {recovery
                          ? "Clinician and pharmacist review is needed."
                          : "Try another demo location or ask your care team."}
                      </small>
                    </div>
                  </div>
                )}
                {!!state.unavailable?.length && (
                  <details className="hint">
                    <summary>
                      Unavailable locations ({state.unavailable.length})
                    </summary>
                    {state.unavailable.join(", ")} did not meet the location,
                    exact-stock, freshness, or pickup criteria.
                  </details>
                )}
                <small className="hint">
                  Estimates are synthetic and unverified by insurance.
                </small>
              </>
            )}
            {option && selection && (
              <div
                className="booking-review"
                ref={reviewRef}
                tabIndex={-1}
                role="region"
                aria-label="Review pickup"
              >
                <span className="eyebrow">PICKUP REVIEW</span>
                <h3>{option.name}</h3>
                <p>
                  {time(option.fulfillment_at)} UTC · {state.order.items.length}{" "}
                  approved treatment item(s)
                </p>
                <button
                  className="primary wide"
                  disabled={busy}
                  onClick={async () => {
                    if (
                      await act(
                        "orders/" +
                          state.order!.order_id +
                          "/" +
                          (recovery ? "recover" : "reserve"),
                        {
                          pharmacy: option.pharmacy_id,
                          slot: option.slot_id,
                          request_key: selection.key,
                          confirmed: true,
                        },
                      )
                    )
                      setSelection(null);
                  }}
                >
                  <Check size={16} />
                  {recovery ? "Confirm alternative pickup" : "Confirm pickup"}
                </button>
                <button className="text-btn" onClick={() => setSelection(null)}>
                  Cancel selection
                </button>
              </div>
            )}
          </div>
        </Card>
      )}
      {booked && state.booking && (
        <Card title="Your pickup" icon={PackageCheck}>
          <div className="card-body">
            <Tag tone="green">{state.booking.stage}</Tag>
            <h3 className="booking-name">
              {state.booking.pharmacy.toLowerCase()} Pharmacy
            </h3>
            <p>{time(state.booking.pickup)} UTC · simulated booking</p>
            <div className="reference">
              Booking reference <b>{state.booking.reference}</b>
            </div>
          </div>
        </Card>
      )}
      {!!state.order && !!state.agent_trace?.length && <Card title="Fulfillment activity" icon={Activity} className="agent-activity"><div className="card-body"><p className="hint">Recorded steps from your booking workflow.</p><ol>{state.agent_trace.slice(-8).map((entry,i)=><li key={entry.at+entry.step+i}><CheckCircle2 size={16}/><span>{entry.message}</span></li>)}</ol>{state.order && !booked && <div className="agent-next"><ArrowRight size={16}/>{state.location ? "Your selection is needed to continue." : "Choose your pickup location to continue."}</div>}</div></Card>}
      {state.order && state.timeline.length > 0 && <details className="patient-history"><summary>View care history</summary><Timeline state={state} /></details>}
    </div>
  );
}
