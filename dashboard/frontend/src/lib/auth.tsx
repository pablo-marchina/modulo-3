"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { usesSyntheticData } from "@/lib/api/source";

export type AuthUser = {
  email: string;
  name: string;
  role: "admin" | "viewer";
};

type AuthState = {
  user: AuthUser | null;
  loading: boolean;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

/**
 * Reads the session from `/api/auth/me` on load (the cookie is httpOnly, so the browser cannot
 * decode it) and exposes the user plus logout. The synthetic build has no backend, so it skips the
 * check and the middleware lets it through.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(!usesSyntheticData);

  useEffect(() => {
    if (usesSyntheticData) return;
    let cancelled = false;
    fetch("/api/auth/me", { credentials: "same-origin" })
      .then((response) => (response.ok ? (response.json() as Promise<AuthUser>) : null))
      .then((data) => {
        if (!cancelled) setUser(data);
      })
      .catch(() => {
        if (!cancelled) setUser(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const logout = useCallback(async () => {
    try {
      await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin" });
    } finally {
      setUser(null);
      if (typeof window !== "undefined") {
        // A full reload is intentional: it clears the TanStack Query cache so the next account
        // never sees the previous one's data, which a client-side navigation would keep.
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination
        window.location.assign("/login");
      }
    }
  }, []);

  return <AuthContext.Provider value={{ user, loading, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (context === null) throw new Error("useAuth must be used within AuthProvider");
  return context;
}
