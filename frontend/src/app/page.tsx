"use client";

import { RunsTable } from "@/components/runs-table";
import { ButtonLink, Card, ErrorBox, PageHeader, money } from "@/components/ui";
import type { Dashboard } from "@/lib/api";
import { useApi } from "@/lib/use-api";

export default function DashboardPage() {
  const { data, error } = useApi<Dashboard>("/dashboard", 3000);
  const kpis = [
    ["Running now", data?.running ?? "—"],
    ["PRs awaiting review", data?.prs_awaiting_review ?? "—"],
    ["In backlog", data?.backlog ?? "—"],
    ["Success rate (7d)", data?.success_rate_7d == null ? "—" : `${Math.round(data.success_rate_7d * 100)}%`],
    ["Spend (7d)", data ? money(data.spend_7d_usd) : "—"],
  ];
  return (
    <>
      <PageHeader title="Dashboard" action={<ButtonLink href="/requests/new">+ New request</ButtonLink>} />
      <ErrorBox error={error} />
      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-5">
        {kpis.map(([label, value]) => (
          <Card key={label as string}>
            <div className="text-muted">{label}</div>
            <div className="mt-1 text-2xl font-semibold">{value}</div>
          </Card>
        ))}
      </div>
      <h2 className="mb-2 font-semibold">Recent runs</h2>
      <Card><RunsTable runs={data?.recent_runs ?? []} /></Card>
    </>
  );
}
