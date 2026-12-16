"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Button, Card, ErrorBox, Field, PageHeader, inputClass } from "@/components/ui";
import { post, type Project, type Run } from "@/lib/api";
import { useApi } from "@/lib/use-api";

function NewRequestForm() {
  const router = useRouter();
  const preselected = useSearchParams().get("project") ?? "";
  const { data: projects } = useApi<Project[]>("/projects");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(form: FormData) {
    setBusy(true);
    setError(null);
    try {
      const run = await post<Run>("/requests", {
        project_id: Number(form.get("project_id")),
        title: form.get("title"),
        body: form.get("body"),
        source_url: (form.get("source_url") as string) || null,
      });
      router.push(`/runs/${run.id}`);
    } catch (e) {
      setError(String(e));
      setBusy(false);
    }
  }

  return (
    <Card className="max-w-2xl">
      <ErrorBox error={error} />
      {projects?.length === 0 && <p className="mb-4 text-warn">Create a project first.</p>}
      <form action={submit}>
        <Field label="Project">
          <select name="project_id" required defaultValue={preselected} key={projects?.length} className={inputClass}>
            {projects?.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </Field>
        <Field label="Title"><input name="title" required className={inputClass} placeholder="Add refund endpoint" /></Field>
        <Field label="What should be built?">
          <textarea name="body" required rows={7} className={inputClass} placeholder="Describe the feature, acceptance criteria, links…" />
        </Field>
        <Field label="Source issue (optional)">
          <input name="source_url" className={inputClass} placeholder="https://github.com/org/repo/issues/12" />
        </Field>
        <div className="flex items-center gap-3">
          <Button type="submit" disabled={busy || !projects?.length}>{busy ? "Starting…" : "Start run →"}</Button>
          <span className="text-muted">Runs automatically; you only review the final PR.</span>
        </div>
      </form>
    </Card>
  );
}

export default function NewRequestPage() {
  return (
    <>
      <PageHeader title="New request" />
      <Suspense>
        <NewRequestForm />
      </Suspense>
    </>
  );
}
