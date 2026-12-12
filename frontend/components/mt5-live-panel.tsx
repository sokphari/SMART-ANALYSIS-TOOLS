"use client";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import { useRealtimeStatus } from "../providers/realtime-provider";

type Connection = { id: string; name: string; connection_status: string; market_data_status: string };
type Quote = { connection_id: string; symbol: string; bid: string; ask: string; spread_price: string; observed_at: string; received_at?: string };
type Snapshot = { connection_id: string; connection_status: string; market_data_status: string; quotes: Quote[] };
export function Mt5LivePanel() {
  const [connections, setConnections] = useState<Connection[]>([]);
  const [selected, setSelected] = useState("");
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [error, setError] = useState("");
  const realtime = useRealtimeStatus();
  const loadConnections = useCallback(async () => { try { const rows = await api<Connection[]>("/mt5/connections"); setConnections(rows); setSelected((current) => rows.some((row) => row.id === current) ? current : rows[0]?.id || ""); } catch (e) { setError(e instanceof Error ? e.message : "Could not load MT5 connections."); } }, []);
  const loadSnapshot = useCallback(async (connectionId: string) => { if (!connectionId) { setSnapshot(null); return; } try { setSnapshot(await api<Snapshot>(`/market/snapshot?connection_id=${encodeURIComponent(connectionId)}`)); setError(""); } catch (e) { setError(e instanceof Error ? e.message : "Market snapshot unavailable."); } }, []);
  useEffect(() => {
    // Load owned connections from the API after mount.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void loadConnections();
  }, [loadConnections]);
  useEffect(() => {
    // Polling updates a server snapshot; the interval is cleaned up on selection changes.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void loadSnapshot(selected);
    const id = window.setInterval(() => void loadSnapshot(selected), 5000);
    return () => window.clearInterval(id);
  }, [selected, loadSnapshot]);
  useEffect(() => {
    const event = realtime.latest;
    if (event?.event !== "market.tick" || event.data.connection_id !== selected) return;
    const incoming = event.data.quotes as Quote[] | undefined;
    if (!incoming) return;
    // This effect consumes the authenticated websocket subscription.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSnapshot((current) => current ? { ...current, market_data_status: "LIVE", quotes: [...current.quotes.filter((q) => !incoming.some((next) => next.symbol === q.symbol)), ...incoming] } : current);
  }, [realtime.latest, selected]);
  const quotes = useMemo(() => snapshot?.quotes ?? [], [snapshot]);
  return <section className="panel" aria-label="MT5 live market data"><div className="panel-head"><div><h2>MT5 market feed</h2><p>Read-only broker snapshots · quote updates use your authenticated realtime channel</p></div><Link href="/settings/connections">Manage connections ↗</Link></div>{connections.length === 0 ? <p>No MT5 connection configured. <Link href="/settings/connections">Create one</Link> to receive live quotes.</p> : <><label className="mt5-connection-select">Connection <select value={selected} onChange={(event) => setSelected(event.target.value)}>{connections.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><p>Bridge: {snapshot?.connection_status ?? "CONNECTING"} · Market data: {snapshot?.market_data_status ?? "UNAVAILABLE"}</p>{quotes.length ? <div className="mt5-quotes">{quotes.map((quote) => <div key={quote.symbol}><span>{quote.symbol}</span><b>Bid {quote.bid}</b><b>Ask {quote.ask}</b><small>Spread {quote.spread_price} · observed {new Date(quote.observed_at).toLocaleTimeString()}</small></div>)}</div> : <p>No broker quotes received. The separate preview chart below is simulated.</p>}</>}{error && <p role="status">{error}</p>}</section>;
}
