export type Role = "clinician" | "patient" | "pharmacy" | "operations";
export type Bundle = { id: string; roles: Partial<Record<Role, string>> };
export type Segment = { at: number | null; speaker: string; text: string };
export type DraftItem = {
  productId: string;
  quantity: number | null;
  explicitInstructions: string;
  evidenceQuote: string;
  strength: string;
  form: string;
  requiresAppointment: boolean;
};
export type Item = {
  product_id: string;
  quantity: number;
  explicit_instructions: string;
  dose: string;
  strength: string;
  form: string;
  requires_appointment?: boolean;
};
export type Visit = {
  live_audio?: boolean;
  patient_recording_consent_at?: string;
  camera_ended?: boolean;
  phase: "scheduled" | "in session" | "review" | "approved";
  consent: boolean;
  segments: Segment[];
  draft: DraftItem[];
  provider: string | null;
  model?: string;
  mode?: string;
  ended_at?: string;
  mentions?: { product: string; label: string; quote: string }[];
};
export type Option = {
  pharmacy_id: string;
  name: string;
  distance_km: number;
  fulfillment_at: string;
  window_end: string | null;
  checked_at: string;
  estimate: number | null;
  slot_id: string | null;
};
export type Lot = {
  lot_id: string;
  pharmacy_id: string;
  product_id: string;
  on_hand: number;
  reserved: number;
  status: string;
  updated_at: string;
};
export type State = {
  version: number;
  catalog: Record<string, string>;
  order: { order_id: string; status: string; items: Item[] } | null;
  approval: { by: string; at: string; version: number } | null;
  location: string | null;
  locations?: string[];
  options?: Option[];
  unavailable?: string[];
  booking: {
    reference: string;
    pharmacy: string;
    stage: string;
    pickup: string;
  } | null;
  agent_trace?: { step: string; message: string; at: string; detail?: string }[];
  timeline: { kind: string; message: string; at: string }[];
  consultation?: Visit;
  camera_ended?: boolean;
  patient_recording_consent?: boolean;
  visit_phase?: Visit["phase"];
  replay?: Segment[];
  provisional?: { after: number; product: string }[];
  alternatives?: { pharmacy: string; pickup: string }[];
  inventory?: Lot[];
  slots?: {
    slot_id: string;
    pharmacy_id: string;
    capacity: number;
    booked: number;
    starts_at: string;
  }[];
  reservations?: {
    reservation_id: string;
    pharmacy_id: string;
    status: string;
  }[];
  proposals?: Record<
    string,
    {
      lot: string;
      product: string;
      pharmacy: string;
      quantity: number;
      status: string;
    }
  >;
  events?: {
    event_type: string;
    entity_id: string;
    reason: string;
    at: string | null;
  }[];
};
export type Action = (
  path: string,
  data?: Record<string, unknown> | Blob,
) => Promise<boolean>;
const apiRoot = (import.meta.env.VITE_API_URL ?? "") + "/api/workspaces";
async function json<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, { cache: "no-store", ...init });
  if (!res.ok) {
    const problem = await res.json().catch(() => ({}));
    throw new Error(
      typeof problem.detail === "string"
        ? problem.detail
        : "Check the required fields and try again.",
    );
  }
  return res.json();
}
export const createDemo = () => json<Bundle>(apiRoot, { method: "POST" });
export function read(bundle: Bundle, role: Role, signal?: AbortSignal) {
  return json<State>(apiRoot + "/" + bundle.id, {
    signal,
    headers: { Authorization: "Bearer " + bundle.roles[role] },
  });
}
export function change(
  bundle: Bundle,
  role: Role,
  path: string,
  body: unknown,
) {
  return json<State>(apiRoot + "/" + bundle.id + "/" + path, {
    method: "POST",
    headers: {
      Authorization: "Bearer " + bundle.roles[role],
      "Content-Type": body instanceof Blob ? body.type : "application/json",
    },
    body: body instanceof Blob ? body : JSON.stringify(body),
  });
}
export function upload(bundle: Bundle, role: Role, file: File) {
  return json<{ transcript: string }>(
    apiRoot + "/" + bundle.id + "/consultation/audio",
    {
      method: "POST",
      headers: {
        Authorization: "Bearer " + bundle.roles[role],
        "Content-Type": "audio/wav",
      },
      body: file,
    },
  );
}
export function roleLink(bundle: Bundle, role: Role) {
  return (
    location.origin +
    "/" +
    role +
    "#" +
    new URLSearchParams({ workspace: bundle.id, key: bundle.roles[role] ?? "" })
  );
}
export function loadBundle(role: Role): Bundle | null {
  const params = new URLSearchParams(location.hash.slice(1));
  if (params.has("workspace") && params.has("key")) {
    const scoped = {
      id: params.get("workspace")!,
      roles: { [role]: params.get("key")! },
    };
    sessionStorage.setItem("medlink", JSON.stringify(scoped));
    history.replaceState(null, "", location.pathname);
    return scoped;
  }
  try {
    return JSON.parse(sessionStorage.getItem("medlink") ?? "null");
  } catch {
    return null;
  }
}

export type CallMessage = { from: string; kind: "offer" | "answer" | "ice"; payload: string };
export type CallReply = { peer: string | null; messages: CallMessage[] };
export function callSignal(bundle: Bundle, role: "clinician" | "patient", client: string, body?: { kind: string; target: string; payload: string }, signal?: AbortSignal) {
  return json<CallReply>(apiRoot + "/" + bundle.id + "/call/signals?client=" + encodeURIComponent(client), {
    method: body ? "POST" : "GET", signal,
    headers: { Authorization: "Bearer " + bundle.roles[role], ...(body ? { "Content-Type": "application/json" } : {}) },
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
}
