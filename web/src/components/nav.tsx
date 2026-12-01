"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS: [string, string][] = [
  ["/", "Library"],
  ["/inbox", "Inbox"],
  ["/sources", "Sources"],
  ["/insights", "Insights"],
  ["/settings", "Settings"],
];

export function Nav() {
  const path = usePathname();
  return (
    <nav className="flex gap-1 text-sm">
      {LINKS.map(([href, label]) => {
        const active = path === href;
        return (
          <Link
            key={href}
            href={href}
            className={
              active
                ? "bg-muted rounded px-2.5 py-1 font-medium"
                : "text-muted-foreground hover:text-foreground rounded px-2.5 py-1"
            }
          >
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
