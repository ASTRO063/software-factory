"use client";

import Link from "next/link";
import { useState } from "react";
import { post, type Request } from "@/lib/api";
import { Card, Labels, PriorityBadge } from "./ui";

const RUNNABLE = new Set(["backlog", "ready", "failed"]);

export function RequestCard({ request, onChange }: { request: Request; onChange: () => void }) {
  const [busy, setBusy] = useState(false);
  const last = request.runs.at(-1);
  return (
    <Card className="mb-2 hover:border-run">
      <Link href={`/requests/${request.id}`} className="block hover:underline">{request.title}</Link>
      <div className="mt-2 flex flex-wrap items-center gap-1">
        <PriorityBadge priority={request.priority} />
        <Labels labels={request.labels} />
      </div>
      <div className="mt-2 flex items-center justify-between text-xs text-muted">
        <span>
          {last ? (
            <Link href={`/runs/${last.id}`} className="hover:underline">
              run #{last.id}{last.status === "running" ? ` · ${last.stage}` : ""}
            </Link>
          ) : "not run yet"}
        </span>
        {RUNNABLE.has(request.status) && (
          <button
            disabled={busy}
            className="rounded border border-ok-strong px-2 py-0.5 text-ok hover:bg-ok-strong/20 disabled:opacity-50"
            onClick={async () => {
              setBusy(true);
              try { await post(`/requests/${request.id}/run`); } finally { setBusy(false); onChange(); }
            }}
          >
            {request.status === "failed" ? "↻ Re-run" : "▶ Run"}
          </button>
        )}
      </div>
    </Card>
  );
}
