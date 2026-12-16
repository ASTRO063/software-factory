"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense, useState } from "react";
import {
  Button, Card, ErrorBox, Field, Labels, PageHeader, PriorityBadge, RequestStatusPill, StatusPill,
  inputClass, money,
} from "@/components/ui";
import { PRIORITIES, parseLabels, patch, post, type Request } from "@/lib/api";
import { useApi } from "@/lib/use-api";

const RUNNABLE = new Set(["backlog", "ready", "failed"]);

function RequestInner() {
  const { id } = useParams<{ id: string }>();
  const { data: r, error, reload } = useApi<Request>(`/requests/${id}`, 3000);
  const [editing, setEditing] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function act(fn: () => Promise<unknown>) {
    setErr(null);
    try { await fn(); reload(); } catch (e) { setErr(String(e)); }
  }

  if (!r) return <ErrorBox error={error} />;

  return (
    <>
      <PageHeader
        title={r.title}
        sub={
          <span className="flex flex-wrap items-center gap-2">
            <RequestStatusPill status={r.status} /> <PriorityBadge priority={r.priority} /> <Labels labels={r.labels} />
            <Link href={`/projects/${r.project_id}`} className="hover:underline">← project board</Link>
          </span>
        }
        action={
          <div className="flex gap-2">
            {r.status === "backlog" && (
              <Button variant="secondary" onClick={() => act(() => patch(`/requests/${id}`, { status: "ready" }))}>Mark ready</Button>
            )}
            {r.status === "pr_open" && (
              <Button variant="secondary" onClick={() => act(() => patch(`/requests/${id}`, { status: "done" }))}>Mark done</Button>
            )}
            {RUNNABLE.has(r.status) && (
              <Button onClick={() => act(() => post(`/requests/${id}/run`))}>{r.status === "failed" ? "↻ Re-run" : "▶ Run"}</Button>
            )}
          </div>
        }
      />
      <ErrorBox error={err} />
      <div className="grid grid-cols-[1.4fr_1fr] gap-4">
        <Card>
          {editing ? (
            <form action={(f) => act(async () => {
              await patch(`/requests/${id}`, {
                title: f.get("title"), body: f.get("body"), priority: f.get("priority"),
                labels: parseLabels((f.get("labels") as string) ?? ""),
              });
              setEditing(false);
            })}>
              <Field label="Title"><input name="title" defaultValue={r.title} className={inputClass} /></Field>
              <Field label="Description"><textarea name="body" defaultValue={r.body} rows={10} className={inputClass} /></Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Priority">
                  <select name="priority" defaultValue={r.priority} className={inputClass}>
                    {PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}
                  </select>
                </Field>
                <Field label="Labels"><input name="labels" defaultValue={r.labels.join(", ")} className={inputClass} /></Field>
              </div>
              <div className="flex gap-2">
                <Button type="submit">Save</Button>
                <Button type="button" variant="secondary" onClick={() => setEditing(false)}>Cancel</Button>
              </div>
            </form>
          ) : (
            <>
              <div className="mb-2 flex justify-between">
                <span className="font-semibold">Description</span>
                {r.status !== "in_progress" && <button className="text-xs text-run hover:underline" onClick={() => setEditing(true)}>Edit</button>}
              </div>
              <pre className="whitespace-pre-wrap font-sans text-sm text-fg">{r.body}</pre>
              {r.source_url && <a href={r.source_url} target="_blank" className="mt-3 block text-xs text-run underline">{r.source_url}</a>}
            </>
          )}
        </Card>
        <Card>
          <div className="mb-2 font-semibold">Runs</div>
          {r.runs.length === 0 && <p className="text-muted">Not run yet.</p>}
          <ul className="space-y-2">
            {[...r.runs].reverse().map((run) => (
              <li key={run.id} className="flex items-center justify-between gap-2">
                <Link href={`/runs/${run.id}`} className="hover:underline">run #{run.id}</Link>
                <span className="text-xs text-muted">{run.attempts} attempt(s) · {money(run.cost_usd)}</span>
                <StatusPill status={run.status} />
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  );
}

export default function RequestPage() {
  return (
    <Suspense>
      <RequestInner />
    </Suspense>
  );
}
