"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { PathwaysLogo } from "@/components/layout/pathways-logo";
import { usesSyntheticData } from "@/lib/api/source";
import { useAuth } from "@/lib/auth";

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
  const { user, loading, logout } = useAuth();
  // The login page brings its own frame; wrapping it in the sidebar would nest a main in a main and
  // show navigation to views that only bounce back. The hooks above still run, so the order is safe.
  if (pathname === "/login") return <>{children}</>;
  // Uploading is an admin action; a viewer does not see the view. The synthetic build has no backend
  // and no roles, so it keeps the view for local demos.
  const canUpload = usesSyntheticData || user?.role === "admin";
  const views = VIEWS.filter((view) => view.href !== "/add-data" || canUpload);

  return (
    <div className="flex min-h-full flex-col lg:flex-row">
      <aside className="border-b border-t-[3px] border-slate-200 border-t-brand-700 bg-white lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-64 lg:shrink-0 lg:flex-col lg:border-b-0 lg:border-r">
        <div className="flex flex-col gap-3 px-4 pt-4 lg:px-5 lg:pt-6">
          <PathwaysLogo />
          <div className="flex flex-col gap-0.5 border-l-2 border-brand-200 pl-3">
            <p className="font-display text-[0.95rem] font-semibold text-brand-900">Care Potential Dashboard</p>
            <p className="text-xs text-slate-600">Breast cancer care, North region, ANS data</p>
          </div>
        </div>
        <nav aria-label="Views" className="px-2 py-3 lg:px-3">
          <ul className="flex flex-wrap gap-1 lg:flex-col lg:flex-nowrap">
            {views.map((view) => {
              const active = pathname === view.href;
              return (
                <li key={view.href}>
                  <Link
                    href={view.href}
                    aria-current={active ? "page" : undefined}
                    className={`block whitespace-nowrap rounded-md px-2.5 py-1.5 text-sm transition-colors lg:px-3 lg:py-2 ${
                      active
                        ? "bg-brand-50 font-semibold text-brand-800 shadow-[inset_2px_0_0_var(--color-brand-700)]"
                        : "font-medium text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                    }`}
                  >
                    {view.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
        <div className="mt-auto flex flex-col gap-2 border-t border-slate-200 px-4 py-4 lg:px-5">
          {!usesSyntheticData && !loading && user && (
            <div className="flex flex-col gap-1">
              <p className="truncate text-xs font-medium text-slate-700" title={user.email}>
                {user.name}
              </p>
              <p className="text-[0.65rem] uppercase tracking-wide text-slate-500">{user.role}</p>
              <button
                type="button"
                onClick={() => void logout()}
                className="self-start text-xs font-medium text-brand-700 underline-offset-2 hover:underline"
              >
                Sign out
              </button>
            </div>
          )}
          <p className="text-xs text-slate-500">
            Built by <span className="font-semibold text-brand-800">Pathways</span>, Group 03, Inteli
          </p>
        </div>
      </aside>
      <main className="min-w-0 flex-1 px-4 py-6 lg:px-8">
        <div className="mx-auto flex w-full max-w-7xl flex-col gap-10">
          {usesSyntheticData && (
            <p role="note" className="rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-950">
              <span className="font-semibold">Synthetic data.</span> This build is not connected to the dashboard API,
              so every figure is illustrative.
            </p>
          )}
          {children}
        </div>
      </main>
    </div>
  );
}
