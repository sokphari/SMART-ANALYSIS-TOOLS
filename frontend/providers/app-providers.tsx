"use client";

import { useEffect, useMemo, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AppContext, type AppContextValue } from "./app-context";
import { AuthProvider } from "./auth-provider";
import { RealtimeProvider } from "./realtime-provider";
import { useUiStore } from "../stores/ui-store";
import en from "../locales/en.json";
import km from "../locales/km.json";

const messages = { en, km };
export function AppProviders({ children }: { children: React.ReactNode }) {
  const [client] = useState(() => new QueryClient());
  const locale = useUiStore((state) => state.locale);
  const theme = useUiStore((state) => state.theme);
  const setLocale = useUiStore((state) => state.setLocale);
  const setTheme = useUiStore((state) => state.setTheme);
  useEffect(() => { void useUiStore.persist.rehydrate(); }, []);
  useEffect(() => { document.documentElement.lang = locale; document.documentElement.dataset.theme = theme; }, [locale, theme]);
  const value = useMemo<AppContextValue>(() => ({locale, theme, setLocale, setTheme, t: (key) => (messages[locale] as Record<string, string>)[key] ?? key}), [locale, theme, setLocale, setTheme]);
  return <QueryClientProvider client={client}><AppContext.Provider value={value}><AuthProvider><RealtimeProvider>{children}</RealtimeProvider></AuthProvider></AppContext.Provider></QueryClientProvider>;
}
