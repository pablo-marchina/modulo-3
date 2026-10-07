"use client";

import { useState, type FormEvent } from "react";
import { PathwaysLogo } from "@/components/layout/pathways-logo";

const inputClass =
  "h-10 w-full min-w-0 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-600/20";

/**
 * The page to land on after signing in, resolved safely against this origin.
 *
 * Resolving with `new URL` (and checking the resulting origin) rejects `next=/\evil.example` and
 * other values a browser would otherwise follow to another site: it starts with "/" and not "//",
 * yet `new URL` turns it into an absolute URL whose origin is not ours. Only a same-origin result
 * is followed; everything else falls back to the overview.
 */
function safeNext(fallback = "/overview"): string {
  const requested = new URLSearchParams(window.location.search).get("next");
  if (!requested) return fallback;
  try {
    const url = new URL(requested, window.location.origin);
    if (url.origin !== window.location.origin) return fallback;
    return `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return fallback;
  }
}

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
        setError(typeof body?.detail === "string" ? body.detail : "Could not sign in. Try again.");
        return;
      }
      window.location.assign(safeNext());

    } catch {
      setError("The dashboard server could not be reached. Check the connection and try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="flex min-h-full flex-col items-center justify-center bg-slate-50 px-4 py-12">
      <div className="flex w-full max-w-sm flex-col gap-6 rounded-lg border border-slate-200 border-t-4 border-t-brand-700 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-2">
          <PathwaysLogo />
          <h1 className="font-display text-xl font-bold text-brand-900">Sign in</h1>
          <p className="text-sm text-slate-600">
            The dashboard is limited to the project team. Use the account you were given.
          </p>
        </div>

        <form onSubmit={submit} className="flex flex-col gap-4">
          <label htmlFor="login-email" className="flex flex-col gap-1 text-xs font-medium text-slate-600">
            Email
            <input
              id="login-email"
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className={inputClass}
            />
          </label>
          <label htmlFor="login-password" className="flex flex-col gap-1 text-xs font-medium text-slate-600">
            Password
            <input
              id="login-password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className={inputClass}
            />
          </label>

          {error && (
            <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={busy}
            className="h-10 rounded-md bg-brand-700 px-4 text-sm font-medium text-white hover:bg-brand-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {busy ? "Signing in..." : "Sign in"}
          </button>
        </form>
      </div>
    </main>
  );
}
