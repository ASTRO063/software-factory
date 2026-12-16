import Link from "next/link";
import type { ReactNode } from "react";
import type { Priority, RequestStatus, RunStatus } from "@/lib/api";

export function PageHeader({ title, sub, action }: { title: string; sub?: ReactNode; action?: ReactNode }) {
  return (
    <div className="mb-6 flex items-start justify-between gap-4">
      <div>
        <h1 className="text-xl font-semibold">{title}</h1>
        {sub && <div className="mt-1 text-sm text-muted">{sub}</div>}
      </div>
      {action}
    </div>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-lg border border-line bg-panel p-4 ${className}`}>{children}</div>;
}

export function ButtonLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link href={href} className="rounded-md bg-ok-strong px-3.5 py-2 text-sm font-semibold text-white hover:brightness-110">
      {children}
    </Link>
  );
}

export function Button(props: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" }) {
  const { variant = "primary", className = "", ...rest } = props;
  const style =
    variant === "primary"
      ? "bg-ok-strong text-white hover:brightness-110"
      : "border border-line bg-panel-2 hover:bg-line";
  return (
    <button
      {...rest}
      className={`rounded-md px-3.5 py-2 text-sm font-semibold disabled:opacity-50 ${style} ${className}`}
    />
  );
}

const statusStyle: Record<RunStatus, string> = {
  queued: "text-muted border-muted",
  running: "text-run border-run",
  pr_open: "text-pr border-pr",
  merged: "text-ok border-ok",
  failed: "text-bad border-bad",
  cancelled: "text-muted border-muted",
};

const statusLabel: Record<RunStatus, string> = {
  queued: "Queued",
  running: "Running",
  pr_open: "PR open",
  merged: "Merged",
  failed: "Failed",
  cancelled: "Cancelled",
};

export function StatusPill({ status }: { status: RunStatus }) {
  return (
    <span className={`rounded-full border px-2 py-0.5 text-xs ${statusStyle[status]}`}>{statusLabel[status]}</span>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="mb-4 block">
      <span className="text-sm text-muted">{label}</span>
      <div className="mt-1">{children}</div>
    </label>
  );
}

export const inputClass =
  "w-full rounded-md border border-line bg-bg px-3 py-2 text-sm outline-none focus:border-run";

export function ErrorBox({ error }: { error: string | null }) {
  if (!error) return null;
  return <div className="mb-4 rounded-md border border-bad/50 bg-bad/10 p-3 text-sm text-bad">{error}</div>;
}

export const money = (n: number) => `$${n.toFixed(2)}`;

const requestStyle: Record<RequestStatus, [string, string]> = {
  backlog: ["Backlog", "text-muted border-muted"],
  ready: ["Ready", "text-fg border-fg"],
  in_progress: ["In progress", "text-run border-run"],
  pr_open: ["PR open", "text-pr border-pr"],
  done: ["Done", "text-ok border-ok"],
  failed: ["Failed", "text-bad border-bad"],
};

export function RequestStatusPill({ status }: { status: RequestStatus }) {
  const [label, style] = requestStyle[status];
  return <span className={`rounded-full border px-2 py-0.5 text-xs ${style}`}>{label}</span>;
}

const priorityStyle: Record<Priority, string> = {
  urgent: "bg-bad/20 text-bad",
  high: "bg-warn/20 text-warn",
  medium: "bg-panel-2 text-muted",
  low: "bg-panel-2 text-muted",
};

export function PriorityBadge({ priority }: { priority: Priority }) {
  return <span className={`rounded px-1.5 py-0.5 text-xs capitalize ${priorityStyle[priority]}`}>{priority}</span>;
}

export function Labels({ labels }: { labels: string[] }) {
  return (
    <>
      {labels.map((l) => (
        <span key={l} className={`rounded px-1.5 py-0.5 text-xs ${l === "suggested" ? "bg-pr/20 text-pr" : "bg-panel-2 text-muted"}`}>
          {l}
        </span>
      ))}
    </>
  );
}
