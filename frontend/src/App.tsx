import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  ChevronRight,
  CircleHelp,
  ClipboardPlus,
  Cross,
  FlaskConical,
  HeartPulse,
  Hospital,
  Layers3,
  Link,
  LoaderCircle,
  RotateCcw,
  SlidersHorizontal,
  Stethoscope,
  Truck,
} from "lucide-react";
import {
  Action,
  Bundle,
  Role,
  State,
  change,
  createDemo,
  loadBundle,
  read,
  roleLink,
  upload,
} from "./api";
import { Clinician } from "./Clinician";
import { Patient } from "./Patient";
import { Operations, Pharmacy } from "./Operations";
import { Footer } from "./ui";

const pages = {
  clinician: {
    title: "Clinician workspace",
    nav: "Clinician",
    icon: Stethoscope,
    area: "Clinical care",
    user: "Dr. Morgan Lee",
    initials: "ML",
  },
  patient: {
    title: "Patient portal",
    nav: "Patient",
    icon: HeartPulse,
    area: "Personal care",
    user: "Alex Reed",
    initials: "AR",
  },
  pharmacy: {
    title: "Pharmacy operations",
    nav: "Pharmacy",
    icon: Hospital,
    area: "Fulfillment",
    user: "Pharmacy team",
    initials: "PT",
  },
  operations: {
    title: "Supply chain",
    nav: "Supply chain",
    icon: Truck,
    area: "Network operations",
    user: "Network team",
    initials: "NT",
  },
};
const presentationRoles: Role[] = ["clinician", "patient"];
const path = location.pathname.split("/")[1];
const isDemo = path === "demo";
const role: Role = Object.hasOwnProperty.call(pages, path)
  ? (path as Role)
  : "clinician";
const page = pages[role];
const initial = loadBundle(role);
let opening: Promise<Bundle> | undefined;
export default function App() {
  const [bundle, setBundle] = useState(initial);
  const [state, setState] = useState<State | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [tools, setTools] = useState(false);
  const [copied, setCopied] = useState(false);
  const gate = useRef(false);
  const generation = useRef(0);
  const latest = useRef<State | null>(null);
  const launch = useCallback(async () => {
    if (gate.current) return;
    gate.current = true;
    setBusy(true);
    try {
      setError("");
      opening ??= createDemo();
      const next = await opening;
      sessionStorage.setItem("medlink", JSON.stringify(next));
      generation.current += 1;
      latest.current = null;
      setState(null);
      setBundle(next);
      setTools(false);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      opening = undefined;
      gate.current = false;
      setBusy(false);
    }
  }, []);
  useEffect(() => {
    if (!initial && path !== "demo") void launch();
  }, [launch]);
  const update = useCallback((next: State) => {
    if (!latest.current || next.version >= latest.current.version) {
      latest.current = next;
      setState(next);
    }
  }, []);
  useEffect(() => {
    if (isDemo || !bundle || !bundle.roles[role]) return;
    const ac = new AbortController();
    const activeGeneration = generation.current;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        if (!gate.current) {
          const next = await read(bundle!, role, ac.signal);
          if (!ac.signal.aborted && activeGeneration === generation.current) update(next);
        }
      } catch (e) {
        if (!ac.signal.aborted && activeGeneration === generation.current) setError((e as Error).message);
      }
      if (!ac.signal.aborted) timer = setTimeout(poll, 1300);
    }
    void poll();
    return () => {
      ac.abort();
      clearTimeout(timer);
    };
  }, [bundle, update]);
  const act: Action = async (action, body = {}) => {
    if (!state || !bundle || gate.current) return false;
    gate.current = true;
    setBusy(true);
    setError("");
    try {
      update(
        await change(bundle, role, action, body instanceof Blob ? body : { ...body, version: latest.current?.version ?? state.version }),
      );
      return true;
    } catch (e) {
      setError((e as Error).message);
      try {
        update(await read(bundle, role));
      } catch {
        /* Poll retries automatically. */
      }
      return false;
    } finally {
      gate.current = false;
      setBusy(false);
    }
  };
  const host = bundle && Object.keys(bundle.roles).length === 4;
  if (isDemo) return (
    <div className="demo-home">
      <header className="demo-top">
        <a className="brand" href="/demo"><span className="brandmark"><Cross size={24} strokeWidth={3}/></span>MedLink</a>
        <span className="demo-badge"><FlaskConical size={15}/> Demo workspace</span>
      </header>
      <main className="demo-content">
        <section className="demo-hero">
          <div>
            <span className="demo-kicker">CONNECTED CARE</span>
            <h1>From consultation<br/>to pickup.</h1>
            <p>The doctor approves treatment. The patient chooses where to collect it. MedLink coordinates the rest.</p>
            <button className="primary" onClick={launch} disabled={busy}>
              {busy ? "Creating visit…" : host ? "Start fresh demo" : "Start demo"}<ArrowUpRight size={17}/>
            </button>
            {error && <p role="alert" className="demo-error">{error}</p>}
          </div>
          <div className="demo-flow" aria-label="How the visit works">
            <div className="demo-step"><span className="demo-step-number">01</span><div><span>DOCTOR</span><h3>Approve treatment</h3><p>Consultation and AI-assisted review.</p></div></div>
            <div className="demo-connector"/>
            <div className="demo-step"><span className="demo-step-number">02</span><div><span>PATIENT</span><h3>Choose pickup</h3><p>Find a pharmacy and confirm a time.</p></div></div>
          </div>
        </section>
        <section className="demo-roles" aria-label="Presentation views">
          <div className="demo-section-head">
            <h2>Two perspectives. One visit.</h2>
            <small>{host && bundle ? "Connected · Visit " + bundle.id.slice(0, 6) + " · open both links below" : "Start a demo to connect both views"}</small>
          </div>
          <div className="demo-role-grid">
            {presentationRoles.map((r) => {
              const Icon = pages[r].icon;
              const doctor = r === "clinician";
              return <article className="demo-role" key={r}>
                <span className="demo-role-icon"><Icon size={26}/></span>
                <div className="demo-role-copy">
                  <h3>{doctor ? "Doctor workspace" : "Patient portal"}</h3>
                  <p>{doctor ? "Start a consultation, review the AI draft, and approve treatment." : "Receive approved treatment, choose a pharmacy, and confirm pickup."}</p>
                </div>
                {host && bundle ? <a href={roleLink(bundle,r)} target="_blank" rel="noreferrer">{doctor ? "Open Doctor" : "Open Patient"}<ArrowUpRight size={16}/></a> : <span className="disabled-link">Awaiting demo start</span>}
              </article>;
            })}
          </div>
        </section>
        <p className="demo-foot">Synthetic patient data and simulated pharmacy bookings. No real prescribing or clinical services.</p>
      </main>
    </div>
  );
  return (
    <div className={"shell role-" + role}>
      <header className="mast">
        <div className="mast-inner">
          <a className="brand" href={host ? "/demo" : "/" + role}>
            <span className="brandmark">
              <Cross size={24} strokeWidth={3} />
            </span>
            MedLink
          </a>
          {host && (
            <nav aria-label="Demo role switch">
              {presentationRoles.map((r) => {
                const Icon = pages[r].icon;
                return (
                  <a
                    className={role === r ? "active" : ""}
                    href={"/" + r}
                    key={r}
                    aria-current={role === r ? "page" : undefined}
                  >
                    <Icon size={16} />
                    {r === "clinician" ? "Doctor" : pages[r].nav}
                  </a>
                );
              })}
            </nav>
          )}
          <div className="mast-end">
            <span className="env">
              <FlaskConical size={14} />
              Demo {bundle ? "· Visit " + bundle.id.slice(0, 6) : "workspace"}
            </span>
            <span className="mini-avatar" title={page.user}>
              {page.initials}
            </span>
          </div>
        </div>
      </header>
      <main data-version={state?.version}>
        <div className="crumb">
          <span>
            <Layers3 size={14} />
            Workspace <ChevronRight size={13} /> {page.area}
          </span>
          {host && (
            <button
              className="text-btn"
              aria-expanded={tools}
              onClick={() => setTools(!tools)}
            >
              <SlidersHorizontal size={14} />
              Demo controls
            </button>
          )}
        </div>
        {tools && host && bundle && (
          <div className="tools">
            <div>
              <b>Presenter tools</b>
              <small>Optional operational views and session controls.</small>
            </div>
            {(Object.keys(pages) as Role[]).map((r) => (
              <a
                key={r}
                target="_blank"
                rel="noreferrer"
                href={roleLink(bundle, r)}
              >
                {pages[r].nav}
                <ArrowUpRight size={13} />
              </a>
            ))}
            <button
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(
                    roleLink(bundle, "patient"),
                  );
                  setCopied(true);
                } catch {
                  setError(
                    "Use the Patient link to open or copy the portal address.",
                  );
                }
              }}
            >
              <Link size={14} />
              {copied ? "Copied" : "Copy patient link"}
            </button>
            <button onClick={launch} disabled={busy}>
              <RotateCcw size={14} />
              New scenario
            </button>
          </div>
        )}
        <div className="page-heading">
          <div className="eyebrow">
            <i />
            MEDLINK {role === "patient" ? "CARE PORTAL" : "CARE NETWORK"}
          </div>
          <h1>{page.title}</h1>
          <p>
            {
              {
                clinician:
                  "Manage the consultation, review the evidence, and authorize treatment.",
                patient: "Your treatment and pickup, in one place.",
                pharmacy:
                  "Manage pickup requests, stock availability, and cold-chain incidents.",
                operations:
                  "Coordinate disruption recovery and replenishment across the network.",
              }[role]
            }
          </p>
        </div>
        {error && (
          <div className="notice warn" role="alert">
            <CircleHelp size={17} />
            <span>{error}</span>
            <button
              onClick={() => {
                setError("");
                if (!bundle) void launch();
              }}
            >
              Retry
            </button>
          </div>
        )}
        {!bundle ? (
          <section className="card launch">
            <ClipboardPlus size={30} />
            <h2>Start a synthetic visit</h2>
            <p>
              Open a private demo with connected doctor and patient views.
            </p>
            <button className="primary" onClick={launch} disabled={busy}>
              Start demo
            </button>
          </section>
        ) : !bundle.roles[role] ? (
          <div className="notice">
            Open the role link supplied by the demo host.
          </div>
        ) : !state ? (
          <div className="empty" role="status">
            <LoaderCircle className="spin" />
            Loading workspace…
          </div>
        ) : role === "clinician" ? (
          <Clinician
            key={bundle.id}
            bundle={bundle}
            state={state}
            act={act}
            busy={busy}
            audio={(f) => upload(bundle, role, f)}
          />
        ) : role === "patient" ? (
          <Patient key={bundle.id} bundle={bundle} state={state} act={act} busy={busy} />
        ) : role === "pharmacy" ? (
          <Pharmacy state={state} act={act} busy={busy} />
        ) : (
          <Operations state={state} act={act} busy={busy} />
        )}
        <Footer />
      </main>
    </div>
  );
}
