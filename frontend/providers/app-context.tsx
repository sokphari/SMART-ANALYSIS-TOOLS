"use client";
import { createContext, useContext } from "react";
export type Locale = "en" | "km";
export type AppContextValue = { locale: Locale; setLocale: (locale: Locale) => void; theme: "dark" | "light"; setTheme: (theme: "dark" | "light") => void; t: (key: string) => string };
export const AppContext = createContext<AppContextValue | null>(null);
export function useApp() { const value = useContext(AppContext); if (!value) throw new Error("AppProviders missing"); return value; }
