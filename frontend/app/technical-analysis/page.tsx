"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "../../lib/api";
import { useAuth } from "../../providers/auth-provider";

type Connection = { id: string; name: string };
type SymbolInfo = { broker_symbol: string };
type Config = { swing_left_bars: number; swing_right_bars: number; equal_level_ticks: number; minimum_fvg_ticks: number; mss_atr_multiplier: string; ema_periods: number[]; rsi_period: number; atr_period: number };
type Readiness = { status: string; reasons: string[]; timeframes: Record<string, { status: string; verified_closed_bars: number; required_closed_bars: number }> };
type RunSummary = { analysis_id: string; symbol: string; analysis_timestamp: string; source: string; analysis_status: string; alignment: string; algorithm_version: string; configuration_version: number };
type TimeframeResult = { timeframe: string; structure: string; analysis_status: string; candles_analyzed: number; events: { kind: string; direction: string; timestamp: string; level: string | null; evidence: Record<string, string> }[]; zones: { kind: string; lower: string; upper: string; status: string; evidence: Record<string, string> }[]; indicators: { name: string; period: number; value: string | null; status: string }[] };
type Result = RunSummary & { timeframes: Record<string, TimeframeResult>; limitations: string[] };
const messageOf = (error: unknown) => error instanceof Error ? error.message : "Request could not be completed.";

export default function TechnicalAnalysisPage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [connections, setConnections] = useState<Connection[]>([]);
  const [connectionId, setConnectionId] = useState("");
  const [symbols, setSymbols] = useState<SymbolInfo[]>([]);
  const [symbol, setSymbol] = useState("");
  const [readiness, setReadiness] = useState<Readiness | null>(null);
  const [configuration, setConfiguration] = useState<Config>({ swing_left_bars: 3, swing_right_bars: 3, equal_level_ticks: 2, minimum_fvg_ticks: 1, mss_atr_multiplier: "1.0", ema_periods: [20, 50, 200], rsi_period: 14, atr_period: 14 });
  const [configurationVersion, setConfigurationVersion] = useState(1);
  const [result, setResult] = useState<Result | null>(null);
  const [history, setHistory] = useState<RunSummary[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { if (!loading && !user) router.replace("/login"); }, [loading, user, router]);
  useEffect(() => { if (user) void api<Connection[]>("/mt5/connections").then(setConnections).catch((e: unknown) => setError(messageOf(e))); }, [user]);
  useEffect(() => {
    if (!connectionId) return;
    void api<SymbolInfo[]>(`/market/symbols?connection_id=${encodeURIComponent(connectionId)}`).then((rows) => { setSymbols(rows); setSymbol((current) => rows.some((row) => row.broker_symbol === current) ? current : rows[0]?.broker_symbol ?? ""); }).catch((e: unknown) => setError(messageOf(e)));
  }, [connectionId]);

  useEffect(() => {
    if (!connectionId) return;
    void api<{ version: number; configuration: Config }>(`/technical-analysis/config?connection_id=${encodeURIComponent(connectionId)}`).then((value) => { setConfiguration(value.configuration); setConfigurationVersion(value.version); }).catch((e: unknown) => setError(messageOf(e)));
  }, [connectionId]);
  async function saveConfiguration() {
    if (!connectionId) return;
    setBusy(true); setError("");
    try {
      const saved = await api<{ version: number; configuration: Config }>("/technical-analysis/config", { method: "PUT", body: JSON.stringify({ connection_id: connectionId, configuration }) });
      setConfiguration(saved.configuration); setConfigurationVersion(saved.version); setResult(null);
    } catch (e: unknown) { setError(messageOf(e)); }
    finally { setBusy(false); }
  }

  async function inspect() {
    if (!connectionId || !symbol) return;
    setBusy(true); setError(""); setResult(null);
    try {
      const request = { connection_id: connectionId, symbol, timeframes: ["H4", "H1", "M15"] };
      const [state, rows] = await Promise.all([
        api<Readiness>("/technical-analysis/readiness", { method: "POST", body: JSON.stringify(request) }),
        api<{ items: RunSummary[] }>(`/technical-analysis/history?connection_id=${encodeURIComponent(connectionId)}&symbol=${encodeURIComponent(symbol)}&limit=10`).catch(() => ({ items: [] })),
      ]);
      setReadiness(state); setHistory(rows.items);
    } catch (e: unknown) { setError(messageOf(e)); }
    finally { setBusy(false); }
  }
  async function run() {
    if (!connectionId || !symbol) return;
    setBusy(true); setError("");
    try {
      const data = await api<Result>("/technical-analysis/run", { method: "POST", body: JSON.stringify({ connection_id: connectionId, symbol, timeframes: ["H4", "H1", "M15"] }) });
      setResult(data);
      const rows = await api<{ items: RunSummary[] }>(`/technical-analysis/history?connection_id=${encodeURIComponent(connectionId)}&symbol=${encodeURIComponent(symbol)}&limit=10`);
      setHistory(rows.items);
    } catch (e: unknown) { setError(messageOf(e)); }
    finally { setBusy(false); }
  }
  if (loading || !user) return <main className="loading-shell">Loading secure workspace…</main>;
  return <main className="settings-shell">
    <header><Link href="/live-market">← Live market</Link><h1>Technical analysis</h1><p>Deterministic price-structure observations from verified, closed broker candles. This is not a trade recommendation or execution tool.</p></header>
    <section className="settings-card market-controls">
      <label>Broker connection<select value={connectionId} onChange={(e) => { setConnectionId(e.target.value); setSymbol(""); setReadiness(null); setResult(null); }}><option value="">Select connection</option>{connections.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      <label>Symbol<select value={symbol} onChange={(e) => setSymbol(e.target.value)}><option value="">Select symbol</option>{symbols.map((s) => <option key={s.broker_symbol} value={s.broker_symbol}>{s.broker_symbol}</option>)}</select></label>
      <button type="button" disabled={busy || !connectionId || !symbol} onClick={() => void inspect()}>{busy ? "Loading…" : "Check readiness"}</button>
      <button type="button" disabled={busy || !connectionId || !symbol || readiness?.status !== "READY"} onClick={() => void run()}>Run analysis</button>
    </section>
    {error && <p role="alert" className="form-error">{error}</p>}
    {connectionId && <section className="settings-card"><h2>Analysis configuration · v{configurationVersion}</h2><p>These deterministic detector defaults affect future runs. They do not estimate profitability.</p><div className="market-controls">
      <label>Swing bars left<input type="number" min="1" max="20" value={configuration.swing_left_bars} onChange={(e) => setConfiguration({ ...configuration, swing_left_bars: Number(e.target.value) })} /></label>
      <label>Swing bars right<input type="number" min="1" max="20" value={configuration.swing_right_bars} onChange={(e) => setConfiguration({ ...configuration, swing_right_bars: Number(e.target.value) })} /></label>
      <label>Equal level tolerance (ticks)<input type="number" min="0" max="1000" value={configuration.equal_level_ticks} onChange={(e) => setConfiguration({ ...configuration, equal_level_ticks: Number(e.target.value) })} /></label>
      <label>Minimum FVG gap (ticks)<input type="number" min="1" max="1000" value={configuration.minimum_fvg_ticks} onChange={(e) => setConfiguration({ ...configuration, minimum_fvg_ticks: Number(e.target.value) })} /></label>
      <label>MSS minimum body / ATR<input type="number" min="0" max="100" step="0.1" value={configuration.mss_atr_multiplier} onChange={(e) => setConfiguration({ ...configuration, mss_atr_multiplier: e.target.value })} /></label>
      <button type="button" disabled={busy} onClick={() => void saveConfiguration()}>Save configuration</button>
    </div></section>}
    {readiness && <section className="settings-card"><h2>Readiness: {readiness.status}</h2><div className="market-quote-header">{Object.entries(readiness.timeframes).map(([tf, state]) => <div key={tf}><small>{tf}</small><b>{state.status}</b><small>{state.verified_closed_bars} / {state.required_closed_bars} verified closed candles</small></div>)}</div>{readiness.reasons.map((reason) => <p key={reason}>{reason}</p>)}<p>Readiness requires verified UTC timestamps and closed candles. A ready dataset means analysis can run; it does not mean a setup exists.</p></section>}
    {result && <>
      <section className="settings-card"><h2>{result.symbol} · {result.alignment.replaceAll("_", " ")}</h2><p>{result.source.toUpperCase()} data · {result.analysis_status} · algorithm {result.algorithm_version} · configuration v{result.configuration_version} · {new Date(result.analysis_timestamp).toLocaleString()}</p><p>Strategy status: NOT IMPLEMENTED · Trade execution: disabled</p></section>
      {Object.values(result.timeframes).map((tf) => <section className="settings-card" key={tf.timeframe}><h2>{tf.timeframe} · {tf.structure}</h2><p>{tf.candles_analyzed} candles · {tf.analysis_status}</p><h3>Indicators</h3><p>{tf.indicators.map((item) => `${item.name}(${item.period}): ${item.value ?? "insufficient data"}`).join(" · ") || "No indicator values"}</p><h3>Events</h3>{tf.events.length ? <ul>{tf.events.map((event, i) => <li key={`${event.kind}-${event.timestamp}-${i}`}>{event.kind} {event.direction} · {new Date(event.timestamp).toLocaleString()}{event.level ? ` · level ${event.level}` : ""}</li>)}</ul> : <p>No events detected.</p>}<h3>Zones</h3>{tf.zones.length ? <ul>{tf.zones.map((zone, i) => <li key={`${zone.kind}-${i}`}>{zone.kind} {zone.lower}–{zone.upper} · {zone.status}</li>)}</ul> : <p>No active zones detected.</p>}</section>)}
      <section className="settings-card"><h2>Limitations</h2><ul>{result.limitations.map((item) => <li key={item}>{item}</li>)}</ul></section>
    </>}
    <section className="settings-card"><h2>Recent analysis history</h2>{history.length ? <ul>{history.map((item) => <li key={item.analysis_id}>{new Date(item.analysis_timestamp).toLocaleString()} · {item.source.toUpperCase()} · {item.alignment.replaceAll("_", " ")} · {item.analysis_status}</li>)}</ul> : <p>No saved runs for this symbol yet. Check readiness to load history.</p>}</section>
  </main>;
}
