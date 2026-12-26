export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type ProjectKind = "existing" | "new_app";
export type RunStatus = "queued" | "running" | "pr_open" | "merged" | "failed" | "cancelled";
export type RequestStatus = "backlog" | "ready" | "in_progress" | "pr_open" | "done" | "failed";
export type Priority = "low" | "medium" | "high" | "urgent";
export type JobStatus = "idle" | "running" | "failed";

export const PRIORITIES: Priority[] = ["urgent", "high", "medium", "low"];

export interface Project {
  id: number;
  name: string;
  kind: ProjectKind;
  repo_url: string | null;
  local_path: string | null;
  default_branch: string;
  template: string | null;
  install_command: string | null;
  test_command: string | null;
  lint_command: string | null;
  conventions: string | null;
  max_attempts: number | null;
  max_cost_usd: number | null;
  brief: string | null;
  brief_status: JobStatus;
  brief_error: string | null;
  brief_reviewed: boolean;
  brief_updated_at: string | null;
  suggest_status: JobStatus;
  suggest_error: string | null;
  created_at: string;
}

export interface RequestBase {
  id: number;
  project_id: number;
  title: string;
  body: string;
  source_url: string | null;
  status: RequestStatus;
  priority: Priority;
  labels: string[];
  created_at: string;
  updated_at: string;
}

export interface RunSummary {
  id: number;
  status: RunStatus;
  stage: string | null;
  attempts: number;
  cost_usd: number;
  pr_url: string | null;
  created_at: string;
}

export interface Request extends RequestBase {
  runs: RunSummary[];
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
  request: RequestBase;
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
  backlog: number;
  success_rate_7d: number | null;
  spend_7d_usd: number;
  recent_runs: Run[];
}

/** Fired on `window` when the API says the session is missing or expired. */
export const LOGGED_OUT = "factory:logged-out";

export interface User {
  id: number;
  email: string;
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
    cache: "no-store",
    credentials: "include", // the login cookie
  });
  if (res.status === 401) window.dispatchEvent(new Event(LOGGED_OUT));
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
  return res.json() as Promise<T>;
}

export const post = <T>(path: string, body?: unknown) =>
  api<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const patch = <T>(path: string, body: unknown) =>
  api<T>(path, { method: "PATCH", body: JSON.stringify(body) });

/** Parse "a, b ,c" into ["a","b","c"]. */
export const parseLabels = (s: string) =>
  s.split(",").map((l) => l.trim()).filter(Boolean);

export interface TraceSummary {
  name: string;
  updated_at: string;
  size: number;
}

/** One line of a local trace (backend/traces/<name>.jsonl). Extra fields depend on `type`. */
export interface TraceRecord {
  ts: string;
  trace: string;
  stage: string;
  type: "agent_start" | "session" | "text" | "thinking" | "tool_use" | "tool_result" | "usage" | "agent_end";
  elapsed_ms: number;
  [key: string]: unknown;
}
