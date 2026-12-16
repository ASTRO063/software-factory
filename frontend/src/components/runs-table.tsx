import Link from "next/link";
import type { Run } from "@/lib/api";
import { StatusPill, money } from "./ui";

export function RunsTable({ runs }: { runs: Run[] }) {
  if (!runs.length) return <p className="text-muted">No runs yet.</p>;
  return (
    <table className="w-full border-collapse">
      <thead>
        <tr className="text-left text-muted">
          {["Request", "Stage", "Attempts", "Status", "Cost"].map((h) => (
            <th key={h} className="border-b border-line p-2 font-normal">{h}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {runs.map((r) => (
          <tr key={r.id} className="hover:bg-panel-2">
            <td className="border-b border-line p-2">
              <Link href={`/runs/${r.id}`} className="hover:underline">{r.request.title}</Link>
            </td>
            <td className="border-b border-line p-2 text-muted">{r.stage ?? "—"}</td>
            <td className="border-b border-line p-2 text-muted">{r.attempts}</td>
            <td className="border-b border-line p-2"><StatusPill status={r.status} /></td>
            <td className="border-b border-line p-2 text-muted">{money(r.cost_usd)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
