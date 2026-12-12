"use client";
import { createContext, useContext } from "react";
import { useAuth } from "./auth-provider";
import { useRealtime } from "../hooks/use-realtime";

type RealtimeState = ReturnType<typeof useRealtime>;
const Context = createContext<RealtimeState>({
  status: "disconnected",
  latest: null,
});
export function RealtimeProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const realtimeEnabled = process.env.NEXT_PUBLIC_ENABLE_REALTIME === "true";
  const state = useRealtime(Boolean(user) && realtimeEnabled);
  return <Context.Provider value={state}>{children}</Context.Provider>;
}
export function useRealtimeStatus() {
  return useContext(Context);
}
