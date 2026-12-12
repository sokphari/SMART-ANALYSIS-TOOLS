"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../lib/api";
import { useApp } from "./app-context";

type User = { id: string; name: string; email: string; roles: string[] };
type AuthContextValue = { user: User | null; loading: boolean; reload: () => Promise<User | null> };
const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const { setLocale, setTheme } = useApp();
  const reload = useCallback(async () => {
    try {
      const response = await api<{ user: User }>("/auth/me");
      setUser(response.user);
      try {
        const preferences = await api<{ language: "en" | "km"; theme: "dark" | "light" }>("/settings");
        setLocale(preferences.language);
        setTheme(preferences.theme);
      } catch {
        // Keep the authenticated session if optional preference loading fails.
      }
      return response.user;
    } catch {
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, [setLocale, setTheme]);
  useEffect(() => {
    // Load the authenticated session after mount; reload updates state after API I/O.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void reload();
  }, [reload]);
  return <AuthContext.Provider value={{ user, loading, reload }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("AuthProvider missing");
  return value;
}
