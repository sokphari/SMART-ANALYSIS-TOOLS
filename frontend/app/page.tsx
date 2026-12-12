"use client";

import { useEffect, useMemo, useRef } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { createChart, CrosshairMode, type CandlestickData, type ISeriesApi, type Time } from "lightweight-charts";
import { CandlestickChart, ChevronDown, Circle, Globe2, SunMoon } from "lucide-react";
import { useApp } from "../providers/app-context";
import { useAuth } from "../providers/auth-provider";
import { useRealtimeStatus } from "../providers/realtime-provider";
import { api } from "../lib/api";
import { Mt5LivePanel } from "../components/mt5-live-panel";

const navigation = [
  { key: "overview", href: "/dashboard", icon: "◫" },
  { key: "live", href: "/live-market", icon: "⌁" },
  { key: "analysis", href: "#", icon: "⌗" },
  { key: "setups", href: "/trading-setups", icon: "◈" },
  { key: "strategies", href: "/strategies", icon: "⚙" },
  { key: "risk", href: "/risk-management/calculator", icon: "◉" },
  { key: "calendar", href: "#", icon: "◷" },
  { key: "backtesting", href: "#", icon: "◴" },
  { key: "journal", href: "#", icon: "▤" },
  { key: "reports", href: "#", icon: "▥" },
  { key: "notifications", href: "#", icon: "◌" },
  { key: "settings", href: "/settings/connections", icon: "⚙" },
];

function Sidebar({ name, email }: { name: string; email: string }) {
  const router = useRouter();
  const { t } = useApp();
  async function signOut() {
    try { await api("/auth/logout", { method: "POST" }); } catch { /* Clear the local view even if the service is unreachable. */ }
    router.push("/login");
  }
  return (
    <aside className="sidebar">
      <div className="brand"><span className="brand-icon">S</span><span>SmartTrade <b>AI</b></span></div>
      <div className="workspace-label">WORKSPACE</div>
      <nav aria-label="Main navigation">
        {navigation.map((item) => item.href === "#" ? (
          <div className="nav-disabled" key={item.key} aria-disabled="true" title={t("comingSoon")}>
            <span className="nav-icon">{item.icon}</span>{t(item.key)}<small>{t("comingSoon")}</small>
          </div>
        ) : (
          <Link className={item.key === "overview" ? "active" : ""} href={item.href} key={item.key}>
            <span className="nav-icon">{item.icon}</span>{t(item.key)}
          </Link>
        ))}
      </nav>
      <div className="sidebar-bottom">
        <span className="avatar">{name.slice(0, 2).toUpperCase()}</span>
        <div className="sidebar-user"><b>{name}</b><small>{email}</small></div>
        <button className="logout-button" onClick={() => void signOut()}>Sign out</button>
      </div>
    </aside>
  );
}

function SimulatedChart() {
  const host = useRef<HTMLDivElement>(null);
  const { theme } = useApp();
  const data = useMemo<CandlestickData<Time>[]>(() => Array.from({ length: 44 }, (_, i) => {
    const base = 2640 + Math.sin(i * 0.47) * 8 + i * 0.22;
    const open = Number(base.toFixed(2));
    const close = Number((base + Math.cos(i * 0.83) * 2.1).toFixed(2));
    const time = Math.floor(Date.UTC(2026, 11, 8, 8, i * 5) / 1000) as Time;
    return { time, open, close, high: Number((Math.max(open, close) + 1.1).toFixed(2)), low: Number((Math.min(open, close) - 1.1).toFixed(2)) };
  }), []);

  useEffect(() => {
    if (!host.current) return;
    const light = theme === "light";
    const chart = createChart(host.current, {
      height: 256,
      layout: { background: { color: light ? "#ffffff" : "#111820" }, textColor: light ? "#647067" : "#75818d", fontFamily: "DM Sans, sans-serif", fontSize: 10 },
      grid: { vertLines: { color: light ? "#edf0ee" : "#1c252e" }, horzLines: { color: light ? "#edf0ee" : "#1c252e" } },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: { borderColor: light ? "#dce3df" : "#222b35" },
      timeScale: { borderColor: light ? "#dce3df" : "#222b35", timeVisible: true, secondsVisible: false },
    });
    const series: ISeriesApi<"Candlestick"> = chart.addCandlestickSeries({
      upColor: "#37b982", downColor: "#d5636c", borderUpColor: "#37b982", borderDownColor: "#d5636c", wickUpColor: "#37b982", wickDownColor: "#d5636c",
    });
    series.setData(data);
    chart.timeScale().fitContent();
    const observer = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width;
      if (width) chart.applyOptions({ width });
    });
    observer.observe(host.current);
    return () => { observer.disconnect(); chart.remove(); };
  }, [data, theme]);

  return (
    <div className="chart-wrap">
      <div className="chart-label">SIMULATED · Illustrative candles</div>
      <div ref={host} className="chart" role="img" aria-label="Simulated XAUUSD candlestick chart. Data is illustrative and not broker data." />
    </div>
  );
}

function PanelHeading({ title, subtitle, trailing }: { title: string; subtitle: string; trailing?: React.ReactNode }) {
  return <div className="panel-head"><div><h2>{title}</h2><p>{subtitle}</p></div>{trailing}</div>;
}

function MarketHeader() {
  return <section className="market-header" aria-label="Market header">
    <div className="header-symbol"><CandlestickChart size={20} /><div><b>XAUUSDc</b><small>Gold · Cent Account</small></div><ChevronDown size={17} /></div>
    <div className="header-price"><strong>$2,648.51</strong><span>+0.34% (+8.92)</span></div>
    <div className="header-quote"><small>Bid</small><b>2648.40</b></div>
    <div className="header-quote"><small>Ask</small><b className="quote-ask">2648.62</b></div>
    <div className="header-quote"><small>Spread</small><b>22 pts</b></div>
    <div className="header-connection"><span><Circle size={9} fill="currentColor" /> MT5: NOT CONNECTED</span><small>SIMULATED DATA · Manual execution only</small></div>
    <div className="header-time"><button type="button"><Globe2 size={14} /> EN / ខ្មែរ</button><b><SunMoon size={14} /> 15:50 UTC+7</b></div>
  </section>;
}

function MarketStrip() {
  return (
    <section className="market-strip" aria-label="Simulated quote">
      <div className="price-block"><span className="muted">XAUUSD · SIMULATED</span><strong>2,643.82 <small className="positive">+0.42%</small></strong></div>
      <div><span className="muted">BID · SIMULATED</span><b>2,643.61</b></div>
      <div><span className="muted">ASK · SIMULATED</span><b>2,644.03</b></div>
      <div><span className="muted">SPREAD · SIMULATED</span><b>0.42</b></div>
      <div><span className="muted">MARKET STATUS</span><b><i className="status-dot" /> SIMULATED</b></div>
      <div className="updated"><span className="muted">DATA MODE</span><b>SIMULATED FIXTURE</b></div>
    </section>
  );
}

function AnalysisPanel() {
  return (
    <section className="panel analysis-panel">
      <PanelHeading title="Market analysis" subtitle="Analysis engine not implemented" trailing={<span className="neutral-pill">NOT AVAILABLE</span>} />
      {[ ["H4", "Higher timeframe"], ["H1", "Market structure"], ["M15", "Entry confirmation"] ].map(([timeframe, title]) => (
        <div className="tf-row" key={timeframe}><span className="tf-tag">{timeframe}</span><div><b>{title}</b><small>Awaiting verified broker data</small></div><span className="direction">—</span></div>
      ))}
      <div className="empty-analysis"><span className="empty-icon">⌁</span><b>No trading analysis available</b><p>Market structure and setup rules are scheduled for later phases.</p></div>
      <div className="panel-foot"><span className="status-pill"><i /> NO SETUP</span><span className="muted">No signals are generated</span></div>
    </section>
  );
}

function RiskPanel() {
  return (
    <section className="panel risk-panel">
      <PanelHeading title="Risk management" subtitle="Unavailable until broker specifications are verified" trailing={<span className="lock">⌑</span>} />
      <div className="risk-grid">{["ACCOUNT EQUITY", "RISK / TRADE", "POSITION SIZE", "RISK / REWARD"].map((label) => <div key={label}><span className="muted">{label}</span><b>—</b></div>)}</div>
      <div className="risk-note">No balance, contract size or tick value is configured. No position size is assumed.</div>
      <button className="secondary-button" disabled>Risk calculator · Coming soon <span>↗</span></button>
    </section>
  );
}

function CalendarPanel() {
  return (
    <section className="panel session-panel">
      <PanelHeading title="Sessions & calendar" subtitle="Asia/Phnom_Penh" trailing={<span className="unknown">STATUS UNKNOWN</span>} />
      <div className="session-empty"><span>◷</span><div><b>Calendar provider not configured</b><small>News risk is unknown. No risk-free assumption is made.</small></div></div>
      <div className="session-footer"><span>Current session</span><b>Unavailable</b><span>Upcoming session</span><b>Unavailable</b></div>
    </section>
  );
}

export default function Home() {
  const router = useRouter();
  const { t, locale, setLocale, theme, setTheme } = useApp();
  const { user, loading } = useAuth();
  const realtime = useRealtimeStatus();
  useEffect(() => { if (!loading && !user) router.replace("/login"); }, [loading, user, router]);

  if (loading || !user) return <main className="loading-shell">Loading secure workspace…</main>;
  return (
    <main className="shell">
      <Sidebar name={user.name} email={user.email} />
      <section className="main">
        <MarketHeader />
        <header className="topbar">
          <div><div className="eyebrow">LOCAL MARKET WORKSPACE</div><h1>{t("marketOverview")}</h1></div>
          <div className="top-actions">
            <span className="symbol-select">XAUUSD <span>PREVIEW</span></span>
            <span className="sim-badge"><i /> {t("simulated")}</span>
            <button className="locale-button" aria-label="Change language" onClick={() => setLocale(locale === "en" ? "km" : "en")}>{locale.toUpperCase()}</button>
            <span className="connection-label"><i className={realtime.status === "connected" ? "connected-dot" : ""} />{realtime.status === "connected" ? "API CONNECTED" : "API OFFLINE"}</span>
            <button className="icon-button" aria-label="Toggle theme" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>{theme === "dark" ? "☼" : "☾"}</button>
            <Link className="profile-link" href="/settings/profile" aria-label="Profile settings">{user.name.slice(0, 2).toUpperCase()}</Link>
          </div>
        </header>
        <div className="notice"><span className="notice-icon">i</span><span><b>Development preview</b> — the MT5 panel shows received broker snapshots. The chart and illustrative market strip remain simulated.</span></div>
        <Mt5LivePanel />
        <MarketStrip />
        <div className="content-grid">
          <section className="panel chart-panel">
            <PanelHeading title="Price action" subtitle="Illustrative chart · not broker data" />
            <div className="timeframes">{["M15", "H1", "H4", "D1"].map((tf, i) => <button disabled className={i === 1 ? "selected" : ""} key={tf}>{tf}</button>)}</div>
            <SimulatedChart />
            <div className="chart-legend"><span><i className="legend-bull" /> Bullish</span><span><i className="legend-bear" /> Bearish</span><span><i className="legend-muted" /> Analysis overlays unavailable</span></div>
          </section>
          <AnalysisPanel />
          <RiskPanel />
          <CalendarPanel />
        </div>
        <footer>SmartTrade AI <span>MT5 status appears in the live panel · Preview chart: SIMULATED · Trading Analysis: NOT AVAILABLE · Trading Execution: MANUAL ONLY</span><span className="build-tag">PHASE 2 BRIDGE</span></footer>
      </section>
    </main>
  );
}
