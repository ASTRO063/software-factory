"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "./auth-gate";

const links = [
  { href: "/", label: "Dashboard" },
  { href: "/projects", label: "Projects" },
  { href: "/requests/new", label: "New request" },
  { href: "/traces", label: "Traces" },
  { href: "/settings", label: "Settings" },
];

export function Sidebar() {
  const path = usePathname();
  const { user, logout } = useAuth();
  return (
    <nav className="flex w-52 flex-col shrink-0 border-r border-line bg-panel p-4">
      <div className="mb-6 font-semibold">🏭 Software Factory</div>
      {links.map((l) => {
        const active = l.href === "/" ? path === "/" : path.startsWith(l.href);
        return (
          <Link
            key={l.href}
            href={l.href}
            className={`block rounded-md px-3 py-2 text-sm ${active ? "bg-panel-2 text-fg" : "text-muted hover:bg-panel-2 hover:text-fg"}`}
          >
            {l.label}
          </Link>
        );
      })}
      <div className="mt-auto border-t border-line pt-3 text-xs text-muted">
        <div className="truncate" title={user.email}>{user.email}</div>
        <button onClick={logout} className="mt-1 hover:text-fg">Log out</button>
      </div>
    </nav>
  );
}
