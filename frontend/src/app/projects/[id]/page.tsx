"use client";

import { Suspense } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ButtonLink, Card, ErrorBox, PageHeader } from "@/components/ui";
import type { Project, Run, RunStatus } from "@/lib/api";
import { useApi } from "@/lib/use-api";

const COLUMNS: { title: string; statuses: RunStatus[] }[] = [
  { title: "Queued", statuses: ["queued"] },
  { title: "Running", statuses: ["running"] },
  { title: "PR open", statuses: ["pr_open"] },
  { title: "Merged", statuses: ["merged"] },
  { title: "Failed", statuses: ["failed", "cancelled"] },
];

function ProjectBoardPageInner() {
  const { id } = useParams<{ id: string }>();
  const { data: project } = useApi<Project>(`/projects/${id}`);
  const { data: runs, error } = useApi<Run[]>(`/runs?project_id=${id}`, 3000);

  return (
    <>
      <PageHeader
        title={project ? `${project.name} · Requests` : "Requests"}
        sub={project?.repo_url ?? project?.template}
        action={<ButtonLink href={`/requests/new?project=${id}`}>+ New request</ButtonLink>}
      />
      <ErrorBox error={error} />
      <div className="grid grid-cols-5 gap-3">
        {COLUMNS.map((col) => (
          <div key={col.title}>
            <h4 className="mb-2 text-muted">{col.title}</h4>
            {runs
              ?.filter((r) => col.statuses.includes(r.status))
              .map((r) => (
                <Link key={r.id} href={`/runs/${r.id}`}>
                  <Card className="mb-2 hover:border-run">
                    <div>{r.request.title}</div>
                    <div className="text-xs text-muted">
                      {r.status === "running" ? `${r.stage} · attempt ${r.attempts}` : `run #${r.id}`}
                    </div>
                  </Card>
                </Link>
              ))}
          </div>
        ))}
      </div>
    </>
  );
}

export default function ProjectBoardPage() {
  return (
    <Suspense>
      <ProjectBoardPageInner />
    </Suspense>
  );
}
