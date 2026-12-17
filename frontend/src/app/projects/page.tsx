"use client";

import Link from "next/link";
import { ButtonLink, Card, ErrorBox, PageHeader } from "@/components/ui";
import type { Project } from "@/lib/api";
import { useApi } from "@/lib/use-api";

export default function ProjectsPage() {
  const { data, error } = useApi<Project[]>("/projects");
  return (
    <>
      <PageHeader title="Projects" action={<ButtonLink href="/projects/new">+ New project</ButtonLink>} />
      <ErrorBox error={error} />
      {data?.length === 0 && <p className="text-muted">No projects yet. Create one to start building.</p>}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {data?.map((p) => (
          <Link key={p.id} href={`/projects/${p.id}`}>
            <Card className="hover:border-run">
              <div className="font-semibold">{p.name}</div>
              <div className="text-muted">
                {p.kind === "existing" ? (p.local_path ?? p.repo_url) : `New app · ${p.template}`}
              </div>
            </Card>
          </Link>
        ))}
      </div>
    </>
  );
}
