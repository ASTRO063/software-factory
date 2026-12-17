"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button, Card, ErrorBox, Field, PageHeader, inputClass } from "@/components/ui";
import { post, type Project, type ProjectKind } from "@/lib/api";

const TEMPLATES = [
  { id: "nextjs-app", label: "Next.js app" },
  { id: "fastapi-service", label: "FastAPI service" },
  { id: "fullstack", label: "Full-stack (Next.js + FastAPI)" },
];

export default function NewProjectPage() {
  const router = useRouter();
  const [kind, setKind] = useState<ProjectKind>("existing");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(form: FormData) {
    setBusy(true);
    setError(null);
    const val = (k: string) => (form.get(k) as string)?.trim() || null;
    try {
      const p = await post<Project>("/projects", {
        name: val("name"),
        kind,
        repo_url: kind === "existing" ? val("repo_url") : null,
        local_path: kind === "existing" ? val("local_path") : null,
        default_branch: val("default_branch") ?? "main",
        template: kind === "new_app" ? val("template") : null,
        install_command: val("install_command"),
        test_command: val("test_command"),
        lint_command: val("lint_command"),
        conventions: val("conventions"),
      });
      router.push(`/projects/${p.id}`);
    } catch (e) {
      setError(String(e));
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader title="New project" />
      <div className="mb-4 flex max-w-2xl gap-4">
        {([
          ["existing", "Connect existing repo", "Build features & fixes"],
          ["new_app", "Create new app", "Start from a template"],
        ] as const).map(([k, title, sub]) => (
          <button key={k} onClick={() => setKind(k)} className="flex-1 text-left">
            <Card className={kind === k ? "border-run" : ""}>
              <div className="font-semibold">{title}</div>
              <div className="text-muted">{sub}</div>
            </Card>
          </button>
        ))}
      </div>
      <Card className="max-w-2xl">
        <ErrorBox error={error} />
        <form action={submit}>
          <Field label="Name"><input name="name" required className={inputClass} placeholder="payments-api" /></Field>
          {kind === "existing" ? (
            <>
              <Field label="Local path (optional): runs use git worktrees of your checkout and its git login">
                <input name="local_path" className={inputClass} placeholder="~/code/payments-api" />
              </Field>
              <Field label="Repository URL (needed if no local path)">
                <input name="repo_url" className={inputClass} placeholder="https://github.com/org/payments-api" />
              </Field>
            </>
          ) : (
            <Field label="Template">
              <select name="template" className={inputClass}>
                {TEMPLATES.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
              </select>
            </Field>
          )}
          <Field label="Default branch"><input name="default_branch" defaultValue="main" className={inputClass} /></Field>
          <div className="grid grid-cols-3 gap-3">
            <Field label="Install command"><input name="install_command" className={inputClass} placeholder="npm ci" /></Field>
            <Field label="Test command"><input name="test_command" className={inputClass} placeholder="npm test" /></Field>
            <Field label="Lint command"><input name="lint_command" className={inputClass} placeholder="npm run lint" /></Field>
          </div>
          <Field label="Conventions (CLAUDE.md-style notes for the agents)">
            <textarea name="conventions" rows={4} className={inputClass} placeholder="Coding standards, architecture notes…" />
          </Field>
          <Button type="submit" disabled={busy}>{busy ? "Creating…" : "Create project"}</Button>
        </form>
      </Card>
    </>
  );
}
