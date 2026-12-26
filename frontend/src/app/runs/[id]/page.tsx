"use client";

import { Suspense } from "react";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Button, Card, ErrorBox, PageHeader, StatusPill, money } from "@/components/ui";
import { API_URL, post, type Run, type RunEvent } from "@/lib/api";
import { useApi } from "@/lib/use-api";

const STAGES = ["setup", "planner", "coder", "tester", "reviewer", "publisher"];

function useRunEvents(runId: string) {
  const { data: history } = useApi<RunEvent[]>(`/runs/${runId}/events`);
  const [live, setLive] = useState<RunEvent[]>([]);
  useEffect(() => {
    const es = new EventSource(`${API_URL}/api/runs/${runId}/stream`, { withCredentials: true });
    es.onmessage = (m) => setLive((prev) => [...prev, JSON.parse(m.data) as RunEvent]);
    return () => es.close();
  }, [runId]);
  const seen = new Set<number>();
  return [...(history ?? []), ...live].filter((e) => !seen.has(e.id) && seen.add(e.id));
}

function Pipeline({ run, events }: { run: Run; events: RunEvent[] }) {
  const done = new Set(events.filter((e) => e.type === "stage_end").map((e) => e.stage));
  return (
    <div className="mb-5 flex flex-wrap items-center gap-2">
      {STAGES.map((s, i) => {
        // A stage is active while it has started but not finished (latest start wins on retries).
        const last = [...events].reverse().find((e) => e.stage === s && (e.type === "stage_start" || e.type === "stage_end"));
        const active = run.status === "running" && last?.type === "stage_start";
        const style = active ? "border-run text-run ring-2 ring-run/20" : done.has(s) ? "border-ok text-ok" : "border-line text-muted";
        return (
          <span key={s} className="flex items-center gap-2">
            {i > 0 && <span className="text-muted">→</span>}
            <span className={`rounded-md border bg-panel px-3 py-1.5 capitalize ${style}`}>
              {done.has(s) ? "✓ " : active ? "● " : ""}{s}
            </span>
          </span>
        );
      })}
    </div>
  );
}

function EventLine({ e }: { e: RunEvent }) {
  const time = new Date(e.ts).toLocaleTimeString();
  const p = e.payload;
  let text: string;
  let cls = "";
  switch (e.type) {
    case "log": text = String(p.text); break;
    case "tool": text = `⚙ ${p.name} ${JSON.stringify(p.input)}`; cls = "text-muted"; break;
    case "tool_result":
      text = `  ${p.is_error ? "✗" : "↳"} ${p.name ?? "result"}${typeof p.duration_ms === "number" ? ` (${(p.duration_ms / 1000).toFixed(1)}s)` : ""}${p.is_error ? `: ${String(p.output).slice(0, 300)}` : ""}`;
      cls = p.is_error ? "text-bad" : "text-muted"; break;
    case "agent_end": {
      const u = (p.usage ?? {}) as Record<string, number>;
      text = `  agent done: ${p.num_turns} turns · ${money(Number(p.cost_usd ?? 0))} · ${(Number(p.duration_ms ?? 0) / 1000).toFixed(1)}s · ${u.input_tokens ?? 0} in / ${u.output_tokens ?? 0} out tokens`;
      cls = "text-muted"; break;
    }
    case "stage_start": text = `── ${e.stage} started`; cls = "text-run"; break;
    case "stage_end": text = `── ${e.stage} finished`; cls = "text-ok"; break;
    case "attempt": text = `attempt ${p.attempt}`; cls = "text-warn"; break;
    case "test_result": text = p.passed ? "tests passed" : `tests failed\n${p.output}`; cls = p.passed ? "text-ok" : "text-bad"; break;
    default: text = `${e.type} ${JSON.stringify(p)}`;
  }
  return (
    <div className={`whitespace-pre-wrap ${cls}`}>
      <span className="text-muted">{time} [{e.stage}] </span>{text}
    </div>
  );
}

function RunPageInner() {
  const { id } = useParams<{ id: string }>();
  const { data: run, error, reload } = useApi<Run>(`/runs/${id}`, 2000);
  const events = useRunEvents(id);
  const logRef = useRef<HTMLDivElement>(null);
  useEffect(() => { logRef.current?.scrollTo({ top: logRef.current.scrollHeight }); }, [events.length]);

  if (!run) return <ErrorBox error={error} />;
  const active = run.status === "queued" || run.status === "running";
  const tools = events.filter((e) => e.type === "tool" && ["Write", "Edit"].includes(String(e.payload.name)));
  const files = [...new Set(tools.map((e) => String((e.payload.input as Record<string, unknown>)?.file_path ?? "")))].filter(Boolean);

  return (
    <>
      <PageHeader
        title={run.request.title}
        sub={<span className="flex items-center gap-2"><StatusPill status={run.status} /> run #{run.id} · attempt {run.attempts} · {money(run.cost_usd)}{run.branch && ` · ${run.branch}`}</span>}
        action={active && <Button variant="secondary" onClick={async () => { await post(`/runs/${id}/cancel`); reload(); }}>Cancel run</Button>}
      />
      {run.pr_url && (
        <Card className="mb-4 border-pr">
          PR ready for review: <a href={run.pr_url} target="_blank" className="text-pr underline">{run.pr_url}</a>
        </Card>
      )}
      {run.error && <Card className="mb-4 border-bad"><pre className="whitespace-pre-wrap font-mono text-xs text-bad">{run.error}</pre></Card>}
      <Pipeline run={run} events={events} />
      <div className="grid grid-cols-[1fr_1.5fr_1fr] gap-3">
        <Card>
          <div className="mb-2 font-semibold">Spec & tasks</div>
          <pre className="whitespace-pre-wrap font-mono text-xs text-muted">{run.spec ?? run.request.body}</pre>
        </Card>
        <Card>
          <div className="mb-2 flex justify-between font-semibold">
            Live log
            <a href={`/traces?name=run-${run.id}`} className="text-xs font-normal text-run underline">Full trace →</a>
          </div>
          <div ref={logRef} className="h-[60vh] overflow-auto font-mono text-xs leading-relaxed">
            {events.map((e) => <EventLine key={e.id} e={e} />)}
            {active && <div className="text-muted">▌</div>}
          </div>
        </Card>
        <Card>
          <div className="mb-2 font-semibold">Files changed</div>
          <ul className="font-mono text-xs text-ok">
            {files.length ? files.map((f) => <li key={f}>{f.split("/run-")[1]?.replace(/^\d+\//, "") ?? f}</li>) : <li className="text-muted">—</li>}
          </ul>
        </Card>
      </div>
    </>
  );
}

export default function RunPage() {
  return (
    <Suspense>
      <RunPageInner />
    </Suspense>
  );
}
