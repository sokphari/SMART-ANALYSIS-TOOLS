"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "../../lib/api";
import { useAuth } from "../../providers/auth-provider";

type Strategy = { code: string; name: string; version: number; description: string; timeframes: string[]; experimental: boolean; enabled_by_default: boolean };

export default function StrategiesPage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [items, setItems] = useState<Strategy[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { if (!loading && !user) router.replace("/login"); }, [loading, user, router]);
  useEffect(() => { if (user) void api<{ items: Strategy[] }>("/strategies").then((data) => setItems(data.items)).catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load strategies.")); }, [user]);
  if (loading || !user) return <main className="loading-shell">Loading secure workspace…</main>;
  return <main className="settings-shell">
    <header><Link href="/dashboard">← Dashboard</Link><h1>Strategy management</h1><p>Registered deterministic rule sets. Experimental technical conditions are not profitability claims or trade instructions.</p></header>
    <nav className="settings-tabs"><Link href="/trading-setups">Trading setups</Link><Link className="selected" href="/strategies">Strategies</Link></nav>
    {error && <p role="alert" className="form-error">{error}</p>}
    {items.map((item) => <section className="settings-card" key={item.code}>
      <div className="panel-head"><div><h2>{item.name}</h2><p>{item.description}</p></div><span className="neutral-pill">{item.enabled_by_default ? "DEFAULT EVALUATION" : "MANUAL EVALUATION"}</span></div>
      <p>Code: {item.code} · Version {item.version} · {item.experimental ? "Experimental" : "Registered"}</p>
      <p>Timeframes: {item.timeframes.join(" / ")}</p>
      <p>Per-connection enablement and configuration versioning are not yet implemented. All strategy evaluations require valid completed MT5 H4/H1/M15 analysis.</p>
      <Link href="/trading-setups">Open setup evaluator →</Link>
    </section>)}
  </main>;
}
