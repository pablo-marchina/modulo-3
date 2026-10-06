"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { usesSyntheticData } from "@/lib/api/source";

export const VIEWS = [
  { href: "/overview", label: "Overview" },
  { href: "/municipalities", label: "Municipalities" },
  { href: "/rankings", label: "Rankings" },
  { href: "/segments", label: "Segments" },
  { href: "/plans", label: "Plans by city" },
  { href: "/model", label: "Model and method" },
  { href: "/add-data", label: "Add new data" },
] as const;

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();

  return (
    <div className="flex min-h-full flex-col lg:flex-row">
      <aside className="border-b border-slate-200 bg-white lg:sticky lg:top-0 lg:h-screen lg:w-60 lg:shrink-0 lg:border-b-0 lg:border-r">
        <div className="flex flex-col gap-1 px-4 pt-4 lg:pt-6">
          <p className="text-base font-semibold text-slate-900">Care Potential Dashboard</p>
          <p className="text-xs text-slate-500">Breast cancer care, North region, ANS data</p>
        </div>
        <nav aria-label="Views" className="overflow-x-auto px-2 py-3 lg:px-3">
          <ul className="flex gap-1 lg:flex-col">
            {VIEWS.map((view) => {
              const active = pathname === view.href;
              return (
                <li key={view.href} className="shrink-0">
                  <Link
                    href={view.href}
                    aria-current={active ? "page" : undefined}
                    className={`block whitespace-nowrap rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                      active ? "bg-teal-50 text-teal-800" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`}
                  >
                    {view.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      </aside>
      <main className="flex min-w-0 flex-1 flex-col gap-6 px-4 py-6 lg:px-8">
        {usesSyntheticData && (
          <p role="note" className="rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-950">
            <span className="font-semibold">Synthetic data.</span> This build is not connected to the dashboard API, so
            every figure is illustrative.
          </p>
        )}
        {children}
      </main>
    </div>
  );
}
