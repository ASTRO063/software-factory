export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type ProjectKind = "existing" | "new_app";
export type RunStatus = "queued" | "running" | "pr_open" | "merged" | "failed" | "cancelled";

export interface Project {
  id: number;
  name: string;
  kind: ProjectKind;
  repo_url: string | null;
  default_branch: string;
  template: string | null;
  install_command: string | null;
  test_command: string | null;
  lint_command: string | null;
  conventions: string | null;
  max_attempts: number | null;
  max_cost_usd: number | null;
  created_at: string;
}

export interface Request {
  id: number;
  project_id: number;
  title: string;
  body: string;
  source_url: string | null;
  created_at: string;
}

export interface Run {
  id: number;
  request_id: number;
  status: RunStatus;
  stage: string | null;
  attempts: number;
  cost_usd: number;
  branch: string | null;
  pr_url: string | null;
  error: string | null;
  spec: string | null;
  started_at: string | null;
  ended_at: string | null;
  created_at: string;
  request: Request;
}

export interface RunEvent {
  id: number;
  run_id: number;
  stage: string;
  type: string;
  payload: Record<string, unknown>;
  ts: string;
}

export interface Dashboard {
  running: number;
  prs_awaiting_review: number;
  success_rate_7d: number | null;
  spend_7d_usd: number;
  recent_runs: Run[];
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
  return res.json() as Promise<T>;
}

export const post = <T>(path: string, body?: unknown) =>
  api<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
