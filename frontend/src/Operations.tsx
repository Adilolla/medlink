import type { State } from "./api";
import { useState } from "react";
import {
  Activity,
  AlertTriangle,
  Boxes,
  CalendarClock,
  Check,
  ClipboardList,
  ListTree,
  PackageCheck,
  Route,
  ShieldCheck,
  Store,
  ThermometerSnowflake,
  Truck,
} from "lucide-react";
import { ViewProps } from "./Patient";
import { Card, Empty, Tag, time } from "./ui";

export function Pharmacy({ state, act, busy }: ViewProps) {
  const [facility, setFacility] = useState("NORTH");
  const lots = state.inventory!.filter((l) => l.pharmacy_id === facility),
    slot = state.slots!.find((s) => s.pharmacy_id === facility);
  const cold = lots.find((l) => l.product_id.startsWith("VAC")),
    blocked = cold?.status === "QUARANTINED";
  const booking = state.booking?.pharmacy === facility ? state.booking : null;
  const stage =
    booking?.stage === "Reserved"
      ? "Pharmacy confirmed"
      : booking?.stage === "Pharmacy confirmed"
        ? "Ready for pickup"
        : null;
  return (
    <>
      <div className="facility">
        <span className="tile">
          <Store size={20} />
        </span>
        <div>
          <small>OPERATING LOCATION</small>
          <label>
            <span className="sr-only">Pharmacy location</span>
            <select
              value={facility}
              onChange={(e) => setFacility(e.target.value)}
            >
              {["NORTH", "CENTRAL", "WEST"].map((v) => (
                <option key={v} value={v}>
                  {v[0] + v.slice(1).toLowerCase()} Pharmacy
                </option>
              ))}
            </select>
          </label>
        </div>
        <Tag tone={blocked ? "red" : "teal"}>
          {blocked ? "Cold-chain incident" : "Simulated inventory"}
        </Tag>
      </div>
      <div className="ops-grid">
        <Card
          title="Incoming orders"
          icon={ClipboardList}
          aside={
            <span className="count">
              {
                state.reservations!.filter((r) => r.pharmacy_id === facility)
                  .length
              }
            </span>
          }
        >
          {booking ? (
            <div className="card-body">
              <div className="order-head">
                <span className="avatar">AR</span>
                <div>
                  <h3>Alex Reed</h3>
                  <small>Order O-001 · {time(booking.pickup)} UTC</small>
                </div>
              </div>
              <Tag tone={booking.stage === "Disrupted" ? "red" : "teal"}>
                {booking.stage}
              </Tag>
              <dl className="facts">
                <div>
                  <dt>Booking</dt>
                  <dd>{booking.reference}</dd>
                </div>
                {state.order?.items.map((i) => (
                  <div key={i.product_id}>
                    <dt>{state.catalog[i.product_id]}</dt>
                    <dd>Qty {i.quantity}</dd>
                  </div>
                ))}
              </dl>
              {stage && (
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => act("booking/stage", { stage })}
                >
                  <Check size={15} />
                  {stage === "Pharmacy confirmed"
                    ? "Confirm with pharmacy"
                    : "Mark ready for pickup"}
                </button>
              )}
            </div>
          ) : (
            <Empty icon={PackageCheck} title="No current pickup">
              Patient-confirmed bookings for this pharmacy appear here.
            </Empty>
          )}
          {state.reservations!.some((r) => r.pharmacy_id === facility) && (
            <details className="inset">
              <summary>Reservation history</summary>
              {state
                .reservations!.filter((r) => r.pharmacy_id === facility)
                .map((r) => (
                  <p key={r.reservation_id}>
                    {r.reservation_id} · {r.status.toLowerCase()}
                  </p>
                ))}
            </details>
          )}
        </Card>
        <Card title="Inventory and capacity" icon={Boxes}>
          <div className="card-body">
            <table>
              <thead>
                <tr>
                  <th>Product / lot</th>
                  <th>Free</th>
                  <th>Held</th>
                  <th>State</th>
                </tr>
              </thead>
              <tbody>
                {lots.map((l) => (
                  <tr key={l.lot_id}>
                    <td>
                      <b>{state.catalog[l.product_id]}</b>
                      <small>{l.lot_id}</small>
                    </td>
                    <td>
                      {l.status === "AVAILABLE" ? l.on_hand - l.reserved : 0}
                    </td>
                    <td>{l.reserved}</td>
                    <td>
                      <Tag tone={l.status === "QUARANTINED" ? "red" : "green"}>
                        {l.status === "QUARANTINED" ? "Blocked" : "Available"}
                      </Tag>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!lots.length && <p className="hint">No current stock reported.</p>}
            {slot && (
              <div className="slot">
                <CalendarClock size={17} />
                <div>
                  <b>
                    {slot.capacity - slot.booked} appointment places available
                  </b>
                  <small>
                    {time(slot.starts_at)} UTC · {slot.slot_id}
                  </small>
                </div>
              </div>
            )}
            {cold && (
              <div className={"incident-box " + (blocked ? "blocked" : "")}>
                <div className="inline">
                  <ThermometerSnowflake size={18} />
                  <strong>
                    {blocked ? "Lot quarantined" : "Cold storage"}
                  </strong>
                </div>
                <p>
                  {blocked
                    ? "New holds are blocked. Affected patients can review alternatives."
                    : "A simulated refrigerator failure quarantines this vaccine lot and releases affected holds."}
                </p>
                <button
                  className="danger-btn"
                  disabled={busy || blocked}
                  onClick={() => act("incidents", { lot: cold.lot_id })}
                >
                  {blocked
                    ? "Quarantine recorded"
                    : "Simulate refrigerator failure"}
                </button>
              </div>
            )}
          </div>
        </Card>
      </div>
      <AgentAudit state={state} />
      <Audit state={state} act={act} busy={busy} />
    </>
  );
}

export function Operations({ state, act, busy }: ViewProps) {
  const proposals = Object.values(state.proposals ?? {});
  const affected = state.reservations!.filter((r) => r.status === "DISRUPTED");
  return (
    <>
      <div className="facility">
        <span className="tile">
          <Route size={20} />
        </span>
        <div>
          <small>REGIONAL NETWORK</small>
          <h3>Pharmacy coordination</h3>
        </div>
        <Tag tone={proposals.length ? "amber" : "green"}>
          {proposals.length
            ? proposals.length + " incident" + (proposals.length > 1 ? "s" : "")
            : "No active incidents"}
        </Tag>
      </div>
      <div className="ops-grid">
        <Card title="Exception queue" icon={AlertTriangle}>
          {!proposals.length ? (
            <Empty icon={ShieldCheck} title="No cold-chain exceptions">
              Pharmacy incidents and affected reservations appear here.
            </Empty>
          ) : (
            <div className="card-body">
              {proposals.map((p) => (
                <div className="exception" key={p.lot}>
                  <Tag tone="red">Cold-storage failure</Tag>
                  <h3>{p.pharmacy.toLowerCase()} Pharmacy</h3>
                  <p>
                    {state.catalog[p.product]} · {p.lot}
                  </p>
                  <dl className="facts">
                    <div>
                      <dt>Lot allocation</dt>
                      <dd>Quarantined</dd>
                    </div>
                    <div>
                      <dt>Affected reservations</dt>
                      <dd>
                        {
                          affected.filter((r) => r.pharmacy_id === p.pharmacy)
                            .length
                        }
                      </dd>
                    </div>
                  </dl>
                </div>
              ))}
            </div>
          )}
        </Card>
        <Card title="Recovery and replenishment" icon={Truck}>
          {proposals.length ? (
            <div className="card-body">
              {state.booking && (
                <div className="slot">
                  <Route size={18} />
                  <div>
                    <b>
                      {state.booking.stage === "Disrupted"
                        ? "Patient reconfirmation pending"
                        : "Current pickup · " +
                          state.booking.pharmacy.toLowerCase()}
                    </b>
                    <small>
                      {state.timeline[state.timeline.length - 1]?.kind ===
                      "escalated"
                        ? "Escalated for clinical review"
                        : state.booking.stage}
                    </small>
                  </div>
                </div>
              )}
              {state.alternatives?.map((a) => (
                <p className="recovery-option" key={a.pharmacy}>
                  <CalendarClock size={15} />
                  Eligible pickup · {a.pharmacy.toLowerCase()} Pharmacy ·{" "}
                  {time(a.pickup)} UTC
                </p>
              ))}
              {proposals.map((p) => (
                <div className="proposal" key={p.lot}>
                  <Tag tone={p.status === "Approved" ? "green" : "amber"}>
                    {p.status}
                  </Tag>
                  <h3>Vaccine replenishment</h3>
                  <p>
                    {p.pharmacy.toLowerCase()} Pharmacy · {p.quantity} unit ·
                    SUP-001
                  </p>
                  {p.status === "Approved" ? (
                    <div className="verified">
                      <Check size={14} />
                      Supplier hold recorded. Receipt pending.
                    </div>
                  ) : (
                    <button
                      className="primary"
                      disabled={busy}
                      onClick={() =>
                        act("replenishments/approve", { lot: p.lot })
                      }
                    >
                      <Truck size={16} />
                      Approve replenishment
                    </button>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <Empty icon={Truck} title="No open proposals">
              Quarantining a vaccine lot creates a supplier recommendation for
              operator approval.
            </Empty>
          )}
        </Card>
      </div>
      <AgentAudit state={state} />
      <Audit state={state} act={act} busy={busy} />
    </>
  );
}
function Audit({ state }: ViewProps) {
  return (
    <Card title="Audit trail" icon={ListTree} className="audit">
      {state.events?.length ? (
        <ol className="timeline">
          {[...state.events].reverse().map((e, i) => (
            <li key={i}>
              <span className="event-dot">
                <Activity size={12} />
              </span>
              <div>
                <strong>
                  {e.event_type.replaceAll("_", " ").toLowerCase()}
                </strong>
                <small>
                  {e.entity_id} · {e.reason}
                  {e.at ? " · " + time(e.at) + " UTC" : ""}
                </small>
              </div>
            </li>
          ))}
        </ol>
      ) : (
        <p className="inset muted">No operational events recorded yet.</p>
      )}
    </Card>
  );
}

function AgentAudit({ state }: {state: State}) {
  return <Card title="Fulfillment agent activity" icon={Activity} className="audit"><div className="card-body">
    <p className="hint">Committed workflow steps from the simulated gateway; no model-generated activity.</p>
    {state.agent_trace?.length ? <ol className="timeline">{[...state.agent_trace].reverse().map((entry,i) => <li key={entry.at+entry.step+i}><span className="event-dot"><Check size={12}/></span><div><strong>{entry.step.replaceAll("_", " ")}</strong><small>{entry.message}{entry.detail ? " · " + entry.detail : ""}</small><small>{time(entry.at)} UTC</small></div></li>)}</ol> : <p className="hint">No completed agent steps yet.</p>}
  </div></Card>;
}
