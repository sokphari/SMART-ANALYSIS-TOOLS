"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "../../../lib/api";
import { useAuth } from "../../../providers/auth-provider";

type Connection = { id: string; name: string };
type Quality = { availability: string; quality: string; heartbeat_age_seconds: number | null; quote_age_seconds: number | null; delivery_mode: string; timestamp_quality: string };
type Coverage = { items: { symbol: string; timeframe: string; synchronized_count: number; target_count: number; status: string; last_sync_at: string | null; timestamp_quality: string }[] };
type Readiness = { status: string; reasons: string[]; timeframes: Record<string, { status: string; verified_closed_bars: number; required_closed_bars: number }> };
export default function MarketDataSettings() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [connections, setConnections] = useState<Connection[]>([]);
  const [connectionId, setConnectionId] = useState("");
  const [symbol, setSymbol] = useState("XAUUSDc");
  const [quality, setQuality] = useState<Quality | null>(null);
  const [coverage, setCoverage] = useState<Coverage | null>(null);
  const [readiness, setReadiness] = useState<Readiness | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { if (!loading && !user) router.replace("/login"); }, [loading, user, router]);
  useEffect(() => { if (user) void api<Connection[]>("/mt5/connections").then((rows) => { setConnections(rows); setConnectionId(rows[0]?.id ?? ""); }).catch((e) => setError(e instanceof Error ? e.message : "Could not load connections.")); }, [user]);
  const load = useCallback(async () => {
    if (!connectionId) return;
    try {
      const [q, c, r] = await Promise.all([
        api<Quality>(`/market/quality?connection_id=${encodeURIComponent(connectionId)}`),
        api<Coverage>(`/market/coverage?connection_id=${encodeURIComponent(connectionId)}`),
        api<Readiness>(`/market/readiness?connection_id=${encodeURIComponent(connectionId)}&symbol=${encodeURIComponent(symbol)}&min_closed_bars=200`),
      ]);
      setQuality(q); setCoverage(c); setReadiness(r); setError("");
    } catch (e) { setError(e instanceof Error ? e.message : "Market data status is unavailable."); }
  }, [connectionId, symbol]);
  useEffect(() => { const initial = window.setTimeout(() => void load(), 0); const id = window.setInterval(() => void load(), 10000); return () => { window.clearTimeout(initial); window.clearInterval(id); }; }, [load]);
  if (loading || !user) return <main className="loading-shell">Loading secure workspace…</main>;
  return <main className="settings-shell"><header><Link href="/dashboard">← Dashboard</Link><h1>Market data quality</h1><p>Readiness and coverage diagnostics for your owner-scoped MT5 data.</p></header><nav className="settings-tabs"><Link href="/settings/profile">Profile</Link><Link href="/settings/security">Security</Link><Link href="/settings/connections">MT5 connections</Link><Link className="selected" href="/settings/market-data">Market data</Link></nav>
    {error && <p role="alert" className="form-error">{error}</p>}
    <section className="settings-card market-controls"><label>Connection<select value={connectionId} onChange={(e) => setConnectionId(e.target.value)}><option value="">Select connection</option>{connections.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label><label>Symbol<input value={symbol} onChange={(e) => setSymbol(e.target.value)} /></label><button type="button" onClick={() => void load()}>Refresh status</button></section>
    <section className="settings-card"><h2>Current quality</h2><p>Availability: <b>{quality?.availability ?? "UNKNOWN"}</b> · Quality: <b>{quality?.quality ?? "UNKNOWN"}</b></p><p>Quote age: {quality?.quote_age_seconds == null ? "unknown" : `${Math.round(quality.quote_age_seconds)} seconds`} · Heartbeat age: {quality?.heartbeat_age_seconds == null ? "unknown" : `${Math.round(quality.heartbeat_age_seconds)} seconds`}</p><p>Delivery: {quality?.delivery_mode ?? "unknown"} · Timestamp quality: {quality?.timestamp_quality ?? "unknown"}</p></section>
    <section className="settings-card"><h2>Historical coverage</h2>{coverage?.items.length ? <div className="market-coverage-list">{coverage.items.map((item) => <article key={`${item.symbol}-${item.timeframe}`}><b>{item.symbol} · {item.timeframe}</b><span>{item.status} · {item.synchronized_count}/{item.target_count} candles</span><small>Last sync: {item.last_sync_at ? new Date(item.last_sync_at).toLocaleString() : "never"} · broker timezone unverified</small></article>)}</div> : <p>No synchronized timeframe history yet.</p>}</section>
    <section className="settings-card"><h2>Analysis data readiness</h2><p>Status: <b>{readiness?.status ?? "UNKNOWN"}</b>. This only describes data suitability; it is not a trade signal.</p>{readiness?.reasons.map((reason) => <p key={reason}>{reason}</p>)}{readiness && Object.entries(readiness.timeframes).map(([tf, state]) => <p key={tf}>{tf}: {state.status} · {state.verified_closed_bars}/{state.required_closed_bars} UTC-verified closed bars</p>)}</section>
    <section className="settings-card"><h2>Recovery</h2><p>Automated gap detection and historical recovery requests are scheduled for a later Phase 3 milestone. No missing candles are fabricated.</p></section>
  </main>;
}
