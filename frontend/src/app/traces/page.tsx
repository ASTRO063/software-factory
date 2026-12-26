"use client";

import Link from "next/link";
import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { Card, ErrorBox, PageHeader, money } from "@/components/ui";
import type { TraceRecord, TraceSummary } from "@/lib/api";
import { useApi } from "@/lib/use-api";

const secs = (ms: unknown) => (typeof ms === "number" ? `${(ms / 1000).toFixed(1)}s` : "—");

/** One agent session: from agent_start to agent_end (a stage of a run, or a brief/suggest job). */
interface Span {
  start: TraceRecord;
  end?: TraceRecord;
  steps: TraceRecord[];
}

function toSpans(records: TraceRecord[]): Span[] {
  const spans: Span[] = [];
  for (const r of records) {
    if (r.type === "agent_start") spans.push({ start: r, steps: [] });
    else if (!spans.length) continue;
    else if (r.type === "agent_end") spans[spans.length - 1].end = r;
    else if (r.type !== "usage") spans[spans.length - 1].steps.push(r);
  }
  return spans;
}

function ToolStats({ records }: { records: TraceRecord[] }) {
  const stats = new Map<string, { calls: number; errors: number; ms: number }>();
  for (const r of records) {
    if (r.type === "tool_use") {
      const s = stats.get(String(r.name)) ?? { calls: 0, errors: 0, ms: 0 };
      s.calls++;
      stats.set(String(r.name), s);
    } else if (r.type === "tool_result" && r.name) {
      const s = stats.get(String(r.name));
      if (s) {
        if (r.is_error) s.errors++;
        s.ms += Number(r.duration_ms ?? 0);
      }
    }
  }
  const rows = [...stats.entries()].sort((a, b) => b[1].calls - a[1].calls);
  const ends = records.filter((r) => r.type === "agent_end");
  const cost = ends.reduce((n, r) => n + Number(r.cost_usd ?? 0), 0);
  return (
    <Card className="mb-3">
      <div className="mb-2 flex gap-6 text-sm">
        <span><span className="text-muted">Agent sessions</span> {records.filter((r) => r.type === "agent_start").length}</span>
        <span><span className="text-muted">Tool calls</span> {records.filter((r) => r.type === "tool_use").length}</span>
        <span><span className="text-muted">Turns</span> {ends.reduce((n, r) => n + Number(r.num_turns ?? 0), 0)}</span>
        <span><span className="text-muted">Cost</span> {money(cost)}</span>
      </div>
      <table className="w-full font-mono text-xs">
        <thead className="text-left text-muted"><tr><th>Tool</th><th>Calls</th><th>Errors</th><th>Time</th></tr></thead>
        <tbody>
          {rows.map(([name, s]) => (
            <tr key={name}><td>{name}</td><td>{s.calls}</td><td className={s.errors ? "text-bad" : ""}>{s.errors}</td><td>{secs(s.ms)}</td></tr>
          ))}
          {!rows.length && <tr><td className="text-muted" colSpan={4}>No tool calls yet</td></tr>}
        </tbody>
      </table>
    </Card>
  );
}

function Step({ r, result }: { r: TraceRecord; result?: TraceRecord }) {
  const at = <span className="text-muted">+{secs(r.elapsed_ms)} </span>;
  const sub = r.parent_tool_use_id ? <span className="text-warn">[subagent] </span> : null;
  if (r.type === "text") return <div className="whitespace-pre-wrap">{at}{sub}{String(r.text)}</div>;
  if (r.type === "thinking")
    return (
      <details>
        <summary className="cursor-pointer text-muted">{at}{sub}💭 thinking</summary>
        <pre className="ml-4 whitespace-pre-wrap text-muted">{String(r.text)}</pre>
      </details>
    );
  if (r.type === "session")
    return <div className="text-muted">{at}session {String(r.session_id)} · tools available: {(r.available_tools as string[] | undefined)?.join(", ")}</div>;
  if (r.type !== "tool_use") return null;
  const status = !result ? "…" : result.is_error ? "✗" : "✓";
  return (
    <details className="rounded border border-line">
      <summary className="cursor-pointer px-2 py-1">
        {at}{sub}<span className={result?.is_error ? "text-bad" : "text-ok"}>{status}</span>{" "}
        <span className="font-semibold">{String(r.name)}</span>{" "}
        <span className="text-muted">{summarize(r.input)}</span>
        {result && <span className="float-right text-muted">{secs(result.duration_ms)}</span>}
      </summary>
      <div className="border-t border-line p-2">
        <div className="text-muted">input</div>
        <pre className="whitespace-pre-wrap">{JSON.stringify(r.input, null, 2)}</pre>
        {result && (
          <>
            <div className="mt-2 text-muted">output</div>
            <pre className={`max-h-96 overflow-auto whitespace-pre-wrap ${result.is_error ? "text-bad" : ""}`}>{String(result.output ?? "")}</pre>
          </>
        )}
      </div>
    </details>
  );
}

function summarize(input: unknown): string {
  if (!input || typeof input !== "object") return "";
  const i = input as Record<string, unknown>;
  const v = i.command ?? i.file_path ?? i.pattern ?? i.path ?? i.description ?? Object.values(i)[0];
  const s = typeof v === "string" ? v : JSON.stringify(v);
  return s && s.length > 120 ? s.slice(0, 120) + "…" : s ?? "";
}

function SpanView({ span }: { span: Span }) {
  const { start, end } = span;
  const results = new Map(span.steps.filter((s) => s.type === "tool_result").map((s) => [String(s.tool_use_id), s]));
  const usage = (end?.usage ?? {}) as Record<string, number>;
  return (
    <Card className="mb-3">
      <div className="mb-1 flex items-baseline justify-between">
        <span className="font-semibold capitalize">{start.stage}</span>
        <span className="font-mono text-xs text-muted">
          {end
            ? `${end.is_error ? "error · " : ""}${money(Number(end.cost_usd ?? 0))} · ${end.num_turns} turns · ${secs(end.duration_ms)} · in ${usage.input_tokens ?? 0} / out ${usage.output_tokens ?? 0} / cache read ${usage.cache_read_input_tokens ?? 0} tok`
            : "running…"}
        </span>
      </div>
      <div className="mb-2 font-mono text-xs text-muted">
        {String(start.model)} · allowed tools: {(start.tools as string[]).join(", ")} · budget {money(Number(start.max_budget_usd ?? 0))}
      </div>
      <details className="mb-2 font-mono text-xs">
        <summary className="cursor-pointer text-muted">prompt & system prompt</summary>
        <pre className="whitespace-pre-wrap">{String(start.prompt)}</pre>
        <hr className="my-2 border-line" />
        <pre className="whitespace-pre-wrap text-muted">{String(start.system_prompt)}</pre>
      </details>
      <div className="space-y-1 font-mono text-xs leading-relaxed">
        {span.steps.map((r, i) => <Step key={i} r={r} result={r.type === "tool_use" ? results.get(String(r.id)) : undefined} />)}
      </div>
      {end && Array.isArray(end.permission_denials) && end.permission_denials.length > 0 && (
        <div className="mt-2 font-mono text-xs text-bad">denied: {JSON.stringify(end.permission_denials)}</div>
      )}
    </Card>
  );
}

function TracesInner() {
  const name = useSearchParams().get("name");
  const { data: list, error } = useApi<TraceSummary[]>("/traces", 5000);
  const { data: records } = useApi<TraceRecord[]>(name ? `/traces/${name}` : null, 2000);
  return (
    <>
      <PageHeader title="Traces" sub="Every agent step, tool call and result, stored locally in backend/traces/" />
      <ErrorBox error={error} />
      <div className="grid grid-cols-[14rem_1fr] gap-3">
        <Card>
          <ul className="space-y-1 font-mono text-xs">
            {list?.map((t) => (
              <li key={t.name}>
                <Link href={`/traces?name=${t.name}`} className={t.name === name ? "text-fg" : "text-muted hover:text-fg"}>
                  {t.name}
                </Link>
                <div className="text-[10px] text-muted">{new Date(t.updated_at).toLocaleString()}</div>
              </li>
            ))}
            {list && !list.length && <li className="text-muted">No traces yet. Start a run or generate a brief.</li>}
          </ul>
        </Card>
        <div>
          {!name && <Card className="text-muted">Pick a trace.</Card>}
          {name && records && (
            <>
              <ToolStats records={records} />
              {toSpans(records).map((s, i) => <SpanView key={i} span={s} />)}
            </>
          )}
        </div>
      </div>
    </>
  );
}

export default function TracesPage() {
  return (
    <Suspense>
      <TracesInner />
    </Suspense>
  );
}
