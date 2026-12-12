"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { createChart, type IChartApi, type ISeriesApi, type CandlestickData, type HistogramData, type Time } from "lightweight-charts";
import { api } from "../../lib/api";
import { useAuth } from "../../providers/auth-provider";
import { useRealtimeStatus } from "../../providers/realtime-provider";

type Connection = { id: string; name: string; connection_status: string; market_data_status: string; configured_symbols: string[] };
type SymbolInfo = { broker_symbol: string; digits: number; point_size: string };
type Candle = { symbol: string; timeframe: string; broker_open_time: string; normalized_open_time_utc: string | null; timestamp_quality: string; open: string; high: string; low: string; close: string; tick_volume: number; is_complete: boolean; lifecycle_status: string; revision_number: number; source: string };
type Quote = { symbol: string; bid: string; ask: string; mid_price: string; spread_price: string; spread_points: string; observed_at: string; received_at: string; source: string; delivery_mode: string };
type Snapshot = { connection_status: string; market_data_status: string; quotes: Quote[] };
type Quality = { availability: string; quality: string; heartbeat_age_seconds: number | null; quote_age_seconds: number | null; delivery_mode: string; timestamp_quality: string };
type AnalysisOverlay = { connection_id: string; source: string; timeframes: Record<string, { zones: { kind: string; lower: string; upper: string; status: string }[] }> };
const timeframes = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"];

function candleTime(candle: Candle): Time {
  const text = candle.normalized_open_time_utc ?? candle.broker_open_time;
  const millis = Date.parse(text.endsWith("Z") || /[+-]\d\d:\d\d$/.test(text) ? text : `${text}Z`);
  return Math.floor(millis / 1000) as Time;
}

export default function LiveMarketPage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const realtime = useRealtimeStatus();
  const [connections, setConnections] = useState<Connection[]>([]);
  const [connectionId, setConnectionId] = useState("");
  const [symbols, setSymbols] = useState<SymbolInfo[]>([]);
  const [symbol, setSymbol] = useState("");
  const [timeframe, setTimeframe] = useState("M15");
  const [candles, setCandles] = useState<Candle[]>([]);
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [quality, setQuality] = useState<Quality | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisOverlay | null>(null);
  const priceLines = useRef<ReturnType<ISeriesApi<"Candlestick">["createPriceLine"]>[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const host = useRef<HTMLDivElement>(null);
  const chart = useRef<IChartApi | null>(null);
  const candleSeries = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volumeSeries = useRef<ISeriesApi<"Histogram"> | null>(null);
  const initializedRange = useRef(false);

  useEffect(() => { if (!loading && !user) router.replace("/login"); }, [loading, user, router]);
  useEffect(() => {
    if (!host.current) return;
    const instance = createChart(host.current, { height: 560, layout: { background: { color: "#111820" }, textColor: "#8b99a8", fontFamily: "DM Sans, sans-serif" }, grid: { vertLines: { color: "#1c252e" }, horzLines: { color: "#1c252e" } }, rightPriceScale: { borderColor: "#26313b" }, timeScale: { borderColor: "#26313b", timeVisible: true, secondsVisible: false }, crosshair: { mode: 0 } });
    chart.current = instance;
    candleSeries.current = instance.addCandlestickSeries({ upColor: "#37b982", downColor: "#d5636c", borderUpColor: "#37b982", borderDownColor: "#d5636c", wickUpColor: "#37b982", wickDownColor: "#d5636c" });
    volumeSeries.current = instance.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "volume", color: "#37b982" });
    instance.priceScale("volume").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
    const observer = new ResizeObserver((entries) => { const width = entries[0]?.contentRect.width; if (width) instance.applyOptions({ width }); });
    observer.observe(host.current);
    return () => { observer.disconnect(); instance.remove(); chart.current = null; candleSeries.current = null; volumeSeries.current = null; };
  }, []);

  const loadConnections = useCallback(async () => {
    try {
      const rows = await api<Connection[]>("/mt5/connections");
      setConnections(rows);
      setConnectionId((current) => rows.some((row) => row.id === current) ? current : rows[0]?.id ?? "");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not load broker connections."); }
  }, []);
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { if (user) void loadConnections(); }, [user, loadConnections]);

  useEffect(() => {
    if (!connectionId) return;
    let active = true;
    api<SymbolInfo[]>(`/market/symbols?connection_id=${encodeURIComponent(connectionId)}`).then((rows) => {
      if (!active) return;
      setSymbols(rows);
      setSymbol((current) => rows.some((item) => item.broker_symbol === current) ? current : rows[0]?.broker_symbol ?? "");
    }).catch((e) => { if (active) setError(e instanceof Error ? e.message : "Could not load broker symbols."); });
    return () => { active = false; };
  }, [connectionId]);

  const refreshMarket = useCallback(async () => {
    if (!connectionId || !symbol) { setCandles([]); setSnapshot(null); setQuality(null); return; }
    setBusy(true);
    try {
      const [rows, quoteSnapshot, status] = await Promise.all([
        api<Candle[]>(`/market/candles?connection_id=${encodeURIComponent(connectionId)}&symbol=${encodeURIComponent(symbol)}&timeframe=${timeframe}&limit=1000`),
        api<Snapshot>(`/market/snapshot?connection_id=${encodeURIComponent(connectionId)}`),
        api<Quality>(`/market/quality?connection_id=${encodeURIComponent(connectionId)}`),
      ]);
      setCandles(rows);
      setSnapshot(quoteSnapshot);
      setQuality(status);
      setError("");
    } catch (e) { setError(e instanceof Error ? e.message : "Market data could not be loaded."); }
    finally { setBusy(false); }
  }, [connectionId, symbol, timeframe]);
  useEffect(() => {
    const initial = window.setTimeout(() => void refreshMarket(), 0);
    const id = window.setInterval(() => void refreshMarket(), 5000);
    return () => { window.clearTimeout(initial); window.clearInterval(id); };
  }, [refreshMarket]);
  useEffect(() => {
    if (!connectionId || !symbol) return;
    let active = true;
    const refreshAnalysis = async () => {
      try {
        const value = await api<AnalysisOverlay>(`/technical-analysis/latest?connection_id=${encodeURIComponent(connectionId)}&symbol=${encodeURIComponent(symbol)}`);
        if (active) setAnalysis(value);
      } catch { if (active) setAnalysis(null); }
    };
    void refreshAnalysis();
    const id = window.setInterval(() => void refreshAnalysis(), 15000);
    return () => { active = false; window.clearInterval(id); };
  }, [connectionId, symbol]);
  useEffect(() => {
    if (!candles.length || !candleSeries.current || !volumeSeries.current) { candleSeries.current?.setData([]); volumeSeries.current?.setData([]); return; }
    const candleData: CandlestickData<Time>[] = candles.map((c) => ({ time: candleTime(c), open: Number(c.open), high: Number(c.high), low: Number(c.low), close: Number(c.close) }));
    const volumeData: HistogramData<Time>[] = candles.map((c) => ({ time: candleTime(c), value: c.tick_volume, color: Number(c.close) >= Number(c.open) ? "#2a8c69" : "#a64d5a" }));
    candleSeries.current.setData(candleData);
    volumeSeries.current.setData(volumeData);
    if (!initializedRange.current) { chart.current?.timeScale().fitContent(); initializedRange.current = true; }
  }, [candles]);
  useEffect(() => { initializedRange.current = false; }, [connectionId, symbol, timeframe]);
  useEffect(() => {
    if (!candleSeries.current) return;
    for (const line of priceLines.current) candleSeries.current.removePriceLine(line);
    priceLines.current = [];
    if (analysis?.source !== "mt5") return;
    const zones = analysis.timeframes[timeframe]?.zones ?? [];
    for (const zone of zones) {
      if (!["OPEN", "TOUCHED", "PARTIALLY_FILLED"].includes(zone.status)) continue;
      const color = zone.kind.includes("BULLISH") || zone.kind === "SUPPORT" || zone.kind.includes("SELL_SIDE") ? "#37b982" : "#d5636c";
      for (const [price, suffix] of [[zone.lower, "low"], [zone.upper, "high"]]) {
        const value = Number(price);
        if (!Number.isFinite(value)) continue;
        priceLines.current.push(candleSeries.current.createPriceLine({ price: value, color, lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: `${zone.kind} ${suffix}` }));
      }
    }
  }, [analysis, timeframe, candles]);
  const realtimeQuoteEvent = realtime.latest?.event === "market.tick" && realtime.latest.data.connection_id === connectionId
    ? realtime.latest.data.quotes as Quote[] | undefined
    : undefined;
  const quote = realtimeQuoteEvent?.find((item) => item.symbol === symbol) ?? snapshot?.quotes.find((item) => item.symbol === symbol);
  if (loading || !user) return <main className="loading-shell">Loading secure workspace…</main>;
  return <main className="settings-shell live-market-shell">
    <header><Link href="/dashboard">← Dashboard</Link><h1>Live market</h1><p>Broker data from your MT5 bridge. Snapshot delivery is sampled; this view does not claim complete tick capture.</p><Link href="/technical-analysis">Technical analysis →</Link></header>
    <nav className="settings-tabs"><Link className="selected" href="/live-market">Live market</Link><Link href="/settings/connections">Connections</Link><Link href="/settings/market-data">Data quality</Link></nav>
    {error && <p role="alert" className="form-error">{error}</p>}
    <section className="settings-card market-controls">
      <label>Broker connection<select value={connectionId} onChange={(e) => { setConnectionId(e.target.value); initializedRange.current = false; }}><option value="">Select connection</option>{connections.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      <label>Symbol<select value={symbol} onChange={(e) => { setSymbol(e.target.value); initializedRange.current = false; }}><option value="">Select symbol</option>{symbols.map((s) => <option key={s.broker_symbol} value={s.broker_symbol}>{s.broker_symbol}</option>)}</select></label>
      <div className="market-timeframes" role="group" aria-label="Chart timeframe">{timeframes.map((value) => <button type="button" className={timeframe === value ? "selected" : ""} key={value} onClick={() => { setTimeframe(value); initializedRange.current = false; }}>{value}</button>)}</div>
    </section>
    <section className="settings-card market-quote-header"><div><small>BID</small><b>{quote?.bid ?? "—"}</b></div><div><small>ASK</small><b>{quote?.ask ?? "—"}</b></div><div><small>SPREAD</small><b>{quote?.spread_price ?? "—"} {quote?.spread_points ? `(${quote.spread_points} points)` : ""}</b></div><div><small>BRIDGE</small><b>{snapshot?.connection_status ?? "UNKNOWN"}</b></div><div><small>MARKET</small><b>{snapshot?.market_data_status ?? "UNAVAILABLE"}</b></div><div><small>QUALITY</small><b>{quality?.quality ?? "UNKNOWN"}</b></div><div><small>DATA SOURCE</small><b>{quote?.source ?? "UNAVAILABLE"}</b></div><div><small>QUOTE DELIVERY</small><b>{quote?.delivery_mode ?? "snapshot"}</b></div></section>
    <section className="settings-card"><div className="panel-head"><div><h2>{symbol || "Market"} · {timeframe}</h2><p>{candles.length} broker candles · {candles[0]?.timestamp_quality === "verified_utc" ? "UTC timestamps verified" : "Broker time shown; timezone unverified"}{busy ? " · Updating" : ""}</p></div><button type="button" onClick={() => void refreshMarket()}>Refresh</button></div><div ref={host} className="market-chart" />{analysis?.source === "mt5" && analysis.timeframes[timeframe]?.zones.some((zone) => ["OPEN", "TOUCHED", "PARTIALLY_FILLED"].includes(zone.status)) && <p>Overlay: active {timeframe} price zones from the latest saved MT5 analysis.</p>}{!candles.length && <p>No broker candles are available for this connection, symbol, and timeframe.</p>}</section>
    <section className="settings-card market-quality-summary"><h2>Data status</h2><p>Availability: {quality?.availability ?? "UNKNOWN"} · quote age: {quality?.quote_age_seconds == null ? "unknown" : `${Math.round(quality.quote_age_seconds)}s`} · heartbeat age: {quality?.heartbeat_age_seconds == null ? "unknown" : `${Math.round(quality.heartbeat_age_seconds)}s`}</p><p>Chart bars distinguish broker completion state in the source records. Analysis readiness does not indicate a trade setup.</p></section>
  </main>;
}
