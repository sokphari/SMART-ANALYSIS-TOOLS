"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "../../lib/api";
import { useAuth } from "../../providers/auth-provider";

type Connection = { id: string; name: string };
type SymbolInfo = { broker_symbol: string };
type Strategy = { code: string; name: string; version: number };
type Rule = { rule_id: string; name: string; required: boolean; state: string; explanation: string; evidence: string[] };
type Evaluation = { evaluation_id: string; setup_id: string | null; symbol: string; source: string; strategy: Strategy; direction: string; setup_status: string; decision: string; rules: Rule[]; conditions: { passed: number; required: number; failed: number; pending: number; unknown: number; completion: number; metric_description: string }; missing_conditions: string[]; risk_validation: string; execution_readiness: string; entry_price: null; stop_loss: null; take_profit: null; position_size: null; trade_execution_enabled: boolean };
type Setup = { id: string; symbol: string; strategy: string; version: number; direction: string; status: string; decision: string; source: string; created_at: string; snapshot: Evaluation };

export default function TradingSetupsPage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [connections, setConnections] = useState<Connection[]>([]);
  const [connectionId, setConnectionId] = useState("");
  const [symbols, setSymbols] = useState<SymbolInfo[]>([]);
  const [symbol, setSymbol] = useState("");
  const [strategies, setStrategies] = useState<Strategy[]>([]);
  const [strategyCode, setStrategyCode] = useState("BOS_FVG_RETEST");
  const [evaluation, setEvaluation] = useState<Evaluation | null>(null);
  const [history, setHistory] = useState<Setup[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (!loading && !user) router.replace("/login"); }, [loading, user, router]);
  useEffect(() => {
    if (!user) return;
    void Promise.all([api<Connection[]>("/mt5/connections"), api<{ items: Strategy[] }>("/strategies")]).then(([rows, registry]) => {
      setConnections(rows); setConnectionId(rows[0]?.id ?? ""); setStrategies(registry.items);
    }).catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load setup prerequisites."));
  }, [user]);
  useEffect(() => {
    if (!connectionId) return;
    let active = true;
    void Promise.all([
      api<SymbolInfo[]>(`/market/symbols?connection_id=${encodeURIComponent(connectionId)}`),
      api<{ items: Setup[] }>(`/setups?connection_id=${encodeURIComponent(connectionId)}&limit=50`),
    ]).then(([rows, setups]) => { if (!active) return; setSymbols(rows); setSymbol((current) => rows.some((row) => row.broker_symbol === current) ? current : rows[0]?.broker_symbol ?? ""); setHistory(setups.items); })
      .catch((e: unknown) => { if (active) setError(e instanceof Error ? e.message : "Could not load connection data."); });
    return () => { active = false; };
  }, [connectionId]);
  async function evaluate() {
    if (!connectionId || !symbol) return;
    setBusy(true); setError(""); setEvaluation(null);
    try {
      const result = await api<Evaluation>("/strategies/evaluate", { method: "POST", body: JSON.stringify({ connection_id: connectionId, symbol, strategy_code: strategyCode }) });
      setEvaluation(result);
      const rows = await api<{ items: Setup[] }>(`/setups?connection_id=${encodeURIComponent(connectionId)}&limit=50`);
      setHistory(rows.items);
    } catch (e: unknown) { setError(e instanceof Error ? e.message : "Evaluation could not be completed."); }
    finally { setBusy(false); }
  }
  if (loading || !user) return <main className="loading-shell">Loading secure workspace…</main>;
  return <main className="settings-shell">
    <header><Link href="/dashboard">← Dashboard</Link><h1>Trading setup validation</h1><p>Read-only candidate analysis over the latest saved technical analysis. A candidate is not an order instruction.</p></header>
    <nav className="settings-tabs"><Link className="selected" href="/trading-setups">Trading setups</Link><Link href="/strategies">Strategies</Link><Link href="/technical-analysis">Technical analysis</Link></nav>
    <section className="settings-card market-controls">
      <label>Broker connection<select value={connectionId} onChange={(e) => { setConnectionId(e.target.value); setSymbols([]); setSymbol(""); setHistory([]); setEvaluation(null); }}><option value="">Select connection</option>{connections.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label>
      <label>Symbol<select value={symbol} onChange={(e) => setSymbol(e.target.value)}><option value="">Select symbol</option>{symbols.map((row) => <option key={row.broker_symbol} value={row.broker_symbol}>{row.broker_symbol}</option>)}</select></label>
      <label>Strategy<select value={strategyCode} onChange={(e) => { setStrategyCode(e.target.value); setEvaluation(null); }}>{strategies.map((row) => <option key={row.code} value={row.code}>{row.name} · v{row.version}</option>)}</select></label>
      <button type="button" disabled={busy || !connectionId || !symbol} onClick={() => void evaluate()}>{busy ? "Evaluating…" : "Evaluate latest analysis"}</button>
    </section>
    {error && <p role="alert" className="form-error">{error}</p>}
    {evaluation && <>
      <section className="settings-card"><p className="eyebrow">{evaluation.source.toUpperCase()} DATA · {evaluation.strategy.code} v{evaluation.strategy.version}</p><h2>{evaluation.decision.replaceAll("_", " ")}</h2><p>Technical status: {evaluation.setup_status} · Direction: {evaluation.direction}</p><p>Rule completion: {evaluation.conditions.passed}/{evaluation.conditions.required} ({(evaluation.conditions.completion * 100).toFixed(0)}%) · {evaluation.conditions.metric_description}</p><p>Risk validation: {evaluation.risk_validation} · Execution readiness: {evaluation.execution_readiness}</p><p>Entry price: Not calculated · Stop loss: Not calculated · Take profit: Not calculated · Lot size: Not calculated</p>{evaluation.source !== "mt5" && <p>This analysis source is not verified MT5 market data; no candidate is available.</p>}</section>
      <section className="settings-card"><h2>Strategy conditions</h2><ul>{evaluation.rules.map((rule, index) => <li key={`${rule.rule_id}-${index}`}><b>{rule.state === "PASS" ? "✓" : rule.state === "FAIL" ? "×" : rule.state === "PENDING" ? "○" : "?"} {rule.name}</b> {rule.required ? "(required)" : "(optional)"}<p>{rule.explanation}{rule.evidence.length ? ` Evidence: ${rule.evidence.join(", ")}` : ""}</p></li>)}</ul><p>Missing conditions: {evaluation.missing_conditions.join(", ") || "None"}</p></section>
    </>}
    <section className="settings-card"><h2>Setup history</h2><p>Setup history is not trading performance history. No win/loss classification is inferred.</p>{history.length ? <ul>{history.map((item) => <li key={item.id}>{new Date(item.created_at).toLocaleString()} · {item.symbol} · {item.strategy} v{item.version} · {item.direction} · {item.status} · {item.source.toUpperCase()}</li>)}</ul> : <p>No technically confirmed setup snapshots for this connection yet.</p>}</section>
  </main>;
}
