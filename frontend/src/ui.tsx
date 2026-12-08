import { ReactNode } from "react";
import {
  Activity,
  Check,
  ClipboardList,
  LucideIcon,
  Pill,
  ShieldCheck,
  Syringe,
} from "lucide-react";
import { State } from "./api";

export const time = (value: string) =>
  new Date(value).toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
    timeZone: "UTC",
  });
export const stamp = (value: number) =>
  Math.floor(value / 60)
    .toString()
    .padStart(2, "0") +
  ":" +
  Math.floor(value % 60)
    .toString()
    .padStart(2, "0");
export function Tag({
  children,
  tone = "",
}: {
  children: ReactNode;
  tone?: string;
}) {
  return <span className={"tag " + tone}>{children}</span>;
}
export function Card({
  title,
  icon: Icon,
  children,
  aside,
  className = "",
}: {
  title: string;
  icon: LucideIcon;
  children: ReactNode;
  aside?: ReactNode;
  className?: string;
}) {
  return (
    <section className={"card " + className}>
      <header className="card-head">
        <span className="tile">
          <Icon size={17} />
        </span>
        <h2>{title}</h2>
        {aside}
      </header>
      {children}
    </section>
  );
}
export function Empty({
  icon: Icon = ClipboardList,
  title,
  children,
}: {
  icon?: LucideIcon;
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="empty">
      <div className="empty-icon">
        <Icon size={26} />
      </div>
      <strong>{title}</strong>
      <p>{children}</p>
    </div>
  );
}
export function DrugIcon({ product }: { product: string }) {
  const Icon = product.startsWith("VAC") ? Syringe : Pill;
  return <Icon size={18} />;
}
export function Timeline({ state }: { state: State }) {
  return (
    <Card icon={Activity} title="Care activity">
      {state.timeline.length === 0 ? (
        <p className="inset muted">
          Updates appear here after clinician approval.
        </p>
      ) : (
        <ol className="timeline">
          {[...state.timeline].reverse().map((event, i) => (
            <li key={i}>
              <span className={"event-dot " + event.kind}>
                <Check size={11} />
              </span>
              <div>
                {event.message}
                <small>{time(event.at)} UTC</small>
              </div>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}
export function Footer() {
  return (
    <footer>
      <ShieldCheck size={14} /> Synthetic healthcare data <span>•</span>{" "}
      Simulated pharmacy and supplier services
    </footer>
  );
}

// Adapted from the shadcn/ui Alert registry primitive to the local color tokens.
export function Alert({
  title,
  children,
  icon: Icon,
  tone = "warn",
}: {
  title: string;
  children: ReactNode;
  icon: LucideIcon;
  tone?: string;
}) {
  return (
    <div role="alert" data-slot="alert" className={"notice " + tone}>
      <Icon size={19} />
      <div>
        <strong data-slot="alert-title">{title}</strong>
        <small data-slot="alert-description">{children}</small>
      </div>
    </div>
  );
}
