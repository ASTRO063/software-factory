import { Card, PageHeader } from "@/components/ui";

const items = [
  ["Team", "Add a teammate or reset a password: `uv run python -m app.create_user <email>` in backend/"],
  ["GitHub", "Uses the `gh` CLI login on the machine running the backend"],
  ["Anthropic", "Agents use the backend's ANTHROPIC_API_KEY or `ant auth login`"],
  ["Notifications", "Slack webhook (coming soon)"],
];

export default function SettingsPage() {
  return (
    <>
      <PageHeader title="Settings" />
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {items.map(([title, desc]) => (
          <Card key={title}><div className="font-semibold">{title}</div><p className="mt-1 text-muted">{desc}</p></Card>
        ))}
      </div>
    </>
  );
}
