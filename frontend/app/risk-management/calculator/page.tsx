"use client";

import Link from "next/link";
import { FormEvent, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "../../../lib/api";
import { useAuth } from "../../../providers/auth-provider";

type Form = Record<string, string>;
type Validation = { check: string; status: string };
type Preview = {
  source: string; verified: boolean; direction: string; account_currency: string;
  account_denomination: string; risk_budget: string; entry_method: string;
  entry_price: string; stop_method: string; stop_loss: string; stop_distance: string;
  target_method: string; take_profit: string; gross_risk_reward: string;
  net_risk_reward: string | null; spread_points: string; position_size: string | null;
  estimated_total_loss: string | null; margin_required: string | null;
  risk_status: string; validation: Validation[]; missing_requirements: string[];
  execution_mode: string; trade_execution_enabled: boolean;
};

const syntheticExample: Form = {
  direction: "BUY", account_currency: "USD", account_denomination: "STANDARD", risk_basis: "equity",
  balance: "100", equity: "100", risk_percent: "1", max_money_risk: "",
  bid: "9.99", ask: "10.00", point_size: "0.01", tick_size: "0.01",
  tick_value_loss: "1", tick_value_profit: "1", volume_min: "0.01", volume_max: "100",
  volume_step: "0.01", maximum_volume: "", stops_level_points: "0", entry_method: "MARKET_ESTIMATE",
  custom_entry: "", zone_lower: "", zone_upper: "", stop_method: "CUSTOM",
  stop_reference: "9.90", stop_buffer: "0", atr_value: "", atr_multiplier: "",
  target_method: "FIXED_RR", target_rr: "2", custom_target: "", maximum_spread_points: "2",
  commission_per_lot_round_turn: "1", slippage_points: "0",
};
const emptyForm: Form = {
  ...Object.fromEntries(Object.keys(syntheticExample).map((key) => [key, ""])),
  direction: "BUY", account_denomination: "UNKNOWN", risk_basis: "equity",
  entry_method: "MARKET_ESTIMATE", stop_method: "CUSTOM", target_method: "FIXED_RR",
};

const baseRequired = [
  "account_currency", "balance", "equity", "risk_percent", "bid", "ask", "point_size", "tick_size",
  "tick_value_loss", "tick_value_profit", "volume_min", "volume_max", "volume_step",
];

export default function RiskCalculatorPage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [form, setForm] = useState<Form>(emptyForm);
  const [result, setResult] = useState<Preview | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (!loading && !user) router.replace("/login"); }, [loading, user, router]);

  const requiredFields = useMemo(() => {
    const fields = [...baseRequired];
    if (["LIMIT_CANDIDATE", "STOP_CANDIDATE", "CUSTOM"].includes(form.entry_method)) fields.push("custom_entry");
    if (form.entry_method === "ZONE_MIDPOINT") fields.push("zone_lower", "zone_upper");
    if (form.stop_method === "ATR") fields.push("atr_value", "atr_multiplier");
    else fields.push("stop_reference");
    if (form.target_method === "FIXED_RR") fields.push("target_rr");
    else fields.push("custom_target");
    return fields;
  }, [form.entry_method, form.stop_method, form.target_method]);

  function set(name: string, value: string) {
    setForm((current) => ({ ...current, [name]: value }));
    setResult(null);
    setError("");
  }
  function loadExample() {
    setForm(syntheticExample);
    setResult(null);
    setError("");
  }
  async function calculate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError(""); setResult(null);
    const body: Record<string, string> = { ...form };
    const optional = [
      "max_money_risk", "maximum_volume", "stops_level_points", "custom_entry", "zone_lower", "zone_upper",
      "stop_reference", "stop_buffer", "atr_value", "atr_multiplier", "target_rr", "custom_target",
      "maximum_spread_points", "commission_per_lot_round_turn", "slippage_points",
    ];
    for (const key of optional) if (!body[key]) delete body[key];
    try { setResult(await api<Preview>("/risk/calculator/preview", { method: "POST", body: JSON.stringify(body) })); }
    catch (e: unknown) { setError(e instanceof Error ? e.message : "Preview could not be calculated."); }
    finally { setBusy(false); }
  }

  if (loading || !user) return <main className="loading-shell">Loading secure workspace…</main>;
  const input = (label: string, key: string, hint: string, type = "number") => <label key={key}>
    <span>{label}{requiredFields.includes(key) ? <i aria-label="required">Required</i> : <i>Optional</i>}</span>
    <input type={type} step={type === "number" ? "any" : undefined} value={form[key] ?? ""} onChange={(event) => set(key, event.target.value)} />
    <small>{hint}</small>
  </label>;
  const select = (label: string, key: string, choices: string[], hint: string) => <label key={key}>
    <span>{label}<i>Required</i></span>
    <select value={form[key] ?? ""} onChange={(event) => set(key, event.target.value)}>{choices.map((choice) => <option key={choice} value={choice}>{choice.replaceAll("_", " ")}</option>)}</select>
    <small>{hint}</small>
  </label>;

  return <main className="settings-shell risk-calculator-shell">
    <header className="risk-page-header">
      <div>
        <Link href="/">← Dashboard</Link>
        <p className="eyebrow">MANUAL PLANNING TOOL</p>
        <h1>Risk calculator</h1>
        <p>Enter assumptions to preview a possible trade size and price levels.</p>
      </div>
      <aside className="risk-simulation-note">
        <strong><span aria-hidden="true">●</span> Simulation only</strong>
        <p>Values are not verified against your broker. This preview cannot approve or place a trade.</p>
        <button type="button" onClick={loadExample}>Load synthetic example</button>
      </aside>
    </header>

    <nav className="settings-tabs" aria-label="Risk management">
      <Link className="selected" href="/risk-management/calculator">Calculator</Link>
      <Link href="/strategies">Strategies</Link>
      <Link href="/trading-setups">Trading setups</Link>
    </nav>

    <form onSubmit={(event) => void calculate(event)}>
      <section className="settings-card risk-step-card">
        <div className="risk-step-heading"><span>1</span><div><h2>Account and risk</h2><p>Use values from the account you want to plan for.</p></div></div>
        <div className="risk-form-grid">
          {select("Direction", "direction", ["BUY", "SELL"], "The direction of this hypothetical trade.")}
          {select("Account denomination", "account_denomination", ["UNKNOWN", "STANDARD", "CENT"], "Cent conversion is not applied in this preview.")}
          {select("Risk based on", "risk_basis", ["equity", "balance"], "Choose which account value sets the risk budget.")}
          {input("Account currency", "account_currency", "For example, USD. No currency conversion is performed.", "text")}
          {input("Balance", "balance", "Account balance in the currency above.")}
          {input("Equity", "equity", "Account equity in the currency above.")}
          {input("Risk percent", "risk_percent", "Percent of balance or equity to use as the risk cap.")}
          {input("Maximum money risk", "max_money_risk", "Optional tighter cap, in the account currency.")}
        </div>
      </section>

      <section className="settings-card risk-step-card">
        <div className="risk-step-heading"><span>2</span><div><h2>Quote and symbol details</h2><p>Enter a quote and contract values supplied by your broker.</p></div></div>
        <div className="risk-form-grid">
          {input("Bid", "bid", "Current bid price.")}
          {input("Ask", "ask", "Current ask price.")}
          {input("Point size", "point_size", "Price represented by one broker point.")}
          {input("Tick size", "tick_size", "Minimum price movement.")}
          {input("Loss tick value", "tick_value_loss", "Tick value per lot when price moves against the trade.")}
          {input("Profit tick value", "tick_value_profit", "Tick value per lot when price moves in your favor.")}
          {input("Minimum volume", "volume_min", "Broker minimum lot size.")}
          {input("Maximum volume", "volume_max", "Broker maximum lot size.")}
          {input("Volume step", "volume_step", "Allowed lot-size increment.")}
          {input("Broker stops level", "stops_level_points", "Minimum stop distance in points, if known.")}
          {input("Maximum volume cap", "maximum_volume", "Optional additional lot-size cap.")}
        </div>
      </section>

      <section className="settings-card risk-step-card">
        <div className="risk-step-heading"><span>3</span><div><h2>Entry, stop, and target</h2><p>Choose how the illustrative price levels should be calculated.</p></div></div>
        <div className="risk-form-grid">
          {select("Entry method", "entry_method", ["MARKET_ESTIMATE", "LIMIT_CANDIDATE", "STOP_CANDIDATE", "ZONE_MIDPOINT", "CUSTOM"], "Market estimates use Ask for BUY and Bid for SELL.")}
          {["LIMIT_CANDIDATE", "STOP_CANDIDATE", "CUSTOM"].includes(form.entry_method) && input("Entry price", "custom_entry", "Your proposed entry price.")}
          {form.entry_method === "ZONE_MIDPOINT" && <>
            {input("Entry zone lower edge", "zone_lower", "Lower price of the setup entry zone.")}
            {input("Entry zone upper edge", "zone_upper", "Upper price of the setup entry zone.")}
          </>}
          {select("Stop method", "stop_method", ["CUSTOM", "STRUCTURAL", "ZONE_INVALIDATION", "ATR"], "Stop loss is placed on the loss side of the entry.")}
          {form.stop_method !== "ATR" && <>
            {input("Stop price or invalidation level", "stop_reference", "Price level that invalidates this hypothetical trade.")}
            {input("Stop buffer", "stop_buffer", "Optional extra distance beyond the reference price.")}
          </>}
          {form.stop_method === "ATR" && <>
            {input("ATR value", "atr_value", "Average True Range for the selected timeframe.")}
            {input("ATR multiplier", "atr_multiplier", "Distance multiplier applied to ATR.")}
          </>}
          {select("Target method", "target_method", ["FIXED_RR", "CUSTOM"], "Choose a reward-to-risk target or enter a target price.")}
          {form.target_method === "FIXED_RR"
            ? input("Target risk/reward ratio", "target_rr", "For example, 2 means a 2:1 gross target.")
            : input("Target price", "custom_target", "Your proposed take-profit price.")}
        </div>
      </section>

      <section className="settings-card risk-step-card">
        <div className="risk-step-heading"><span>4</span><div><h2>Estimated costs</h2><p>Costs are assumptions unless you verify them with your broker.</p></div></div>
        <div className="risk-form-grid risk-cost-grid">
          {input("Maximum spread", "maximum_spread_points", "Optional maximum spread in broker points.")}
          {input("Commission per lot", "commission_per_lot_round_turn", "Optional round-turn commission in account currency.")}
          {input("Adverse slippage", "slippage_points", "Optional estimated slippage in broker points.")}
        </div>
      </section>

      {error && <p role="alert" className="form-error risk-error">{error}</p>}
      <div className="risk-submit-row">
        <p>Example values are synthetic. A pending preview is not a trade signal.</p>
        <button className="primary-button risk-submit" type="submit" disabled={busy || requiredFields.some((key) => !form[key])}>
          {busy ? "Calculating preview…" : "Calculate preview"}
        </button>
      </div>
    </form>

    {result && <section className="settings-card risk-result-card" aria-live="polite">
      <div className="risk-result-heading">
        <div><p className="eyebrow">{result.source.replaceAll("_", " ")} · UNVERIFIED</p><h2>Preview result</h2></div>
        <span className={`risk-status-pill ${result.risk_status === "BLOCKED" ? "blocked" : "pending"}`}>{result.risk_status}</span>
      </div>
      <p className="risk-result-intro">{result.direction} · {result.account_currency} · {result.account_denomination.replaceAll("_", " ")} · No order will be sent.</p>
      <div className="risk-result-grid">
        <div><small>Risk budget</small><strong>{result.risk_budget} {result.account_currency}</strong></div>
        <div><small>Entry estimate</small><strong>{result.entry_price}</strong></div>
        <div><small>Stop loss</small><strong>{result.stop_loss}</strong></div>
        <div><small>Take profit</small><strong>{result.take_profit}</strong></div>
        <div><small>Position size</small><strong>{result.position_size ?? "Unavailable"}</strong></div>
        <div><small>Gross risk/reward</small><strong>{result.gross_risk_reward}</strong></div>
      </div>
      <p className="risk-result-footnote">Net R:R: {result.net_risk_reward ?? "Unavailable"} · Estimated loss: {result.estimated_total_loss ?? "Unavailable"} · Margin: not calculated</p>
      <details className="risk-details"><summary>Validation checks and missing information</summary>
        <ul>{result.validation.map((item) => <li key={item.check}><span>{item.status}</span>{item.check.replaceAll("_", " ")}</li>)}</ul>
        <h3>Still needed before a real risk decision</h3>
        <ul>{result.missing_requirements.map((item) => <li key={item}>{item}</li>)}</ul>
      </details>
    </section>}
  </main>;
}
