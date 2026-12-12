"use client";
import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "../../../lib/api";

type Connection = { id: string; name: string; broker_server: string | null; configured_symbols: string[]; configured_timeframes: string[]; connection_status: string; market_data_status: string; last_heartbeat_at: string | null; last_quote_at: string | null; account_sync_enabled: boolean };
type Credential = { api_key: string; expires_at: string | null };
export default function ConnectionsSettings() {
  const router = useRouter();
  const [items, setItems] = useState<Connection[]>([]);
  const [credential, setCredential] = useState<Credential | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setItems(await api<Connection[]>("/mt5/connections")); } catch { router.replace("/login"); } }, [router]);
  useEffect(() => {
    // Fetch server-owned settings after mount; state changes when the request resolves.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);
  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    const formElement = event.currentTarget;
    const form = new FormData(event.currentTarget);
    try {
      const connection = await api<Connection>("/mt5/connections", { method: "POST", body: JSON.stringify({ name: form.get("name"), broker_server: form.get("server") || null, symbols: String(form.get("symbols") || "").split(",").map((v) => v.trim()).filter(Boolean), timeframes: String(form.get("timeframes") || "M15,H1,H4").split(",").map((v) => v.trim()).filter(Boolean), account_sync_enabled: form.get("account") === "on" }) });
      const generated = await api<Credential>(`/mt5/connections/${connection.id}/credentials`, { method: "POST" });
      setCredential(generated); setMessage("Connection created. Copy its key now; it is shown only once."); await load(); formElement.reset();
    } catch (err) { setError(err instanceof Error ? err.message : "Could not create the connection."); } finally { setBusy(false); }
  }
  async function rotate(id: string) { setError(""); try { setCredential(await api<Credential>(`/mt5/connections/${id}/credentials/rotate`, { method: "POST" })); setMessage("The old key was revoked. Copy the replacement now; it is shown only once."); } catch (err) { setError(err instanceof Error ? err.message : "Key rotation failed."); } }
  async function revoke(id: string) { if (!window.confirm("Revoke this bridge key? The EA will stop sending data.")) return; try { await api(`/mt5/connections/${id}/credentials`, { method: "DELETE" }); setMessage("Bridge key revoked."); } catch (err) { setError(err instanceof Error ? err.message : "Revocation failed."); } }
  async function remove(id: string) { try { await api(`/mt5/connections/${id}`, { method: "DELETE" }); await load(); setMessage("Connection disabled and its active keys revoked."); } catch (err) { setError(err instanceof Error ? err.message : "Could not disable connection."); } }
  return <main className="settings-shell"><header><Link href="/dashboard">← Dashboard</Link><h1>MT5 connections</h1><p>Connect a desktop MetaTrader 5 terminal with a read-only Expert Advisor.</p></header><nav className="settings-tabs"><Link href="/settings/profile">Profile</Link><Link href="/settings/security">Security</Link><Link className="selected" href="/settings/connections">MT5 connections</Link></nav>
    {error && <p role="alert" className="form-error">{error}</p>}{message && <p role="status" className="form-success">{message}</p>}
    {credential && <section className="settings-card"><h2>Copy the new bridge key</h2><p>This key is displayed once. Store it in the EA inputs in MetaTrader 5 and do not share it.</p><textarea readOnly rows={3} value={credential.api_key} onFocus={(e) => e.currentTarget.select()} /><button type="button" onClick={() => void navigator.clipboard.writeText(credential.api_key)}>Copy key</button><button type="button" onClick={() => setCredential(null)}>I saved it</button><p>Set the backend URL and connection ID from this page in the EA. Add that exact backend origin to MetaTrader’s allowed WebRequest URLs.</p></section>}
    <form className="settings-card" onSubmit={(e) => void create(e)}><h2>Add broker connection</h2><label>Connection name<input name="name" minLength={2} maxLength={120} required placeholder="Demo account" /></label><label>Broker server<input name="server" placeholder="Broker server name" /></label><label>Symbols<input name="symbols" defaultValue="XAUUSDc" /></label><label>Timeframes<input name="timeframes" defaultValue="M15,H1,H4" /></label><label><input type="checkbox" name="account" /> Enable optional account snapshots</label><button disabled={busy}>{busy ? "Creating…" : "Create connection and key"}</button></form>
    <section className="settings-card"><h2>Your connections</h2>{items.length === 0 ? <p>No broker connections yet.</p> : items.map((item) => <article className="connection-card" key={item.id}><h3>{item.name}</h3><p>{item.broker_server || "Broker server pending"} · Bridge: {item.connection_status} · Market data: {item.market_data_status}</p><p>Symbols: {item.configured_symbols.join(", ") || "not configured"} · Timeframes: {item.configured_timeframes.join(", ")}</p><code>{item.id}</code><p>Last heartbeat: {item.last_heartbeat_at ? new Date(item.last_heartbeat_at).toLocaleString() : "Never"} · Last quote: {item.last_quote_at ? new Date(item.last_quote_at).toLocaleString() : "Never"}</p><button type="button" onClick={() => void rotate(item.id)}>Rotate key</button> <button type="button" onClick={() => void revoke(item.id)}>Revoke key</button> <button type="button" onClick={() => void remove(item.id)}>Disable connection</button></article>)}</section>
  </main>;
}
