"use client";

import { useParams } from "next/navigation";
import { Suspense, useState } from "react";
import { BriefPanel } from "@/components/brief-panel";
import { RequestCard } from "@/components/request-card";
import { Button, ButtonLink, ErrorBox, PageHeader } from "@/components/ui";
import { PRIORITIES, post, type Project, type Request, type RequestStatus } from "@/lib/api";
import { useApi } from "@/lib/use-api";

const COLUMNS: { title: string; statuses: RequestStatus[] }[] = [
  { title: "Backlog", statuses: ["backlog"] },
  { title: "Ready", statuses: ["ready"] },
  { title: "In progress", statuses: ["in_progress"] },
  { title: "PR open", statuses: ["pr_open"] },
  { title: "Done / Failed", statuses: ["done", "failed"] },
];

const byPriority = (a: Request, b: Request) => PRIORITIES.indexOf(a.priority) - PRIORITIES.indexOf(b.priority);

function ProjectBoardInner() {
  const { id } = useParams<{ id: string }>();
  const project = useApi<Project>(`/projects/${id}`, 3000);
  const requests = useApi<Request[]>(`/requests?project_id=${id}`, 3000);
  const [error, setError] = useState<string | null>(null);
  const p = project.data;
  const suggesting = p?.suggest_status === "running";
  const reload = () => { project.reload(); requests.reload(); };

  return (
    <>
      <PageHeader
        title={p?.name ?? "Project"}
        sub={p?.local_path ?? p?.repo_url ?? p?.template}
        action={
          <div className="flex gap-2">
            <Button
              variant="secondary"
              disabled={!p?.brief || suggesting}
              title={p?.brief ? "Ask an agent for improvement ideas" : "Generate the brief first"}
              onClick={async () => {
                setError(null);
                try { await post(`/projects/${id}/suggest`); } catch (e) { setError(String(e)); }
                reload();
              }}
            >
              {suggesting ? "Suggesting…" : "✨ Suggest features"}
            </Button>
            <ButtonLink href={`/requests/new?project=${id}`}>+ New request</ButtonLink>
          </div>
        }
      />
      <ErrorBox error={error ?? project.error ?? requests.error} />
      {p?.suggest_status === "failed" && <ErrorBox error={`Suggestions failed: ${p.suggest_error}`} />}
      {p && <BriefPanel project={p} onChange={reload} />}
      <div className="grid grid-cols-5 gap-3">
        {COLUMNS.map((col) => {
          const items = (requests.data ?? []).filter((r) => col.statuses.includes(r.status)).sort(byPriority);
          return (
            <div key={col.title}>
              <h4 className="mb-2 text-muted">{col.title} <span className="text-xs">({items.length})</span></h4>
              {items.map((r) => <RequestCard key={r.id} request={r} onChange={reload} />)}
            </div>
          );
        })}
      </div>
    </>
  );
}

export default function ProjectBoardPage() {
  return (
    <Suspense>
      <ProjectBoardInner />
    </Suspense>
  );
}
