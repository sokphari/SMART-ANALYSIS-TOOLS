"use client";
import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "../../../lib/api";

type Session = { id: string; created_at: string; expires_at: string };
export default function SecuritySettings() {
  const router = useRouter();
  const [sessions, setSessions] = useState<Session[]>([]);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const load = useCallback(async () => {
    try {
      const result = await api<{ items: Session[] }>("/auth/sessions");
      setSessions(result.items);
    } catch {
      router.replace("/login");
    }
  }, [router]);
  useEffect(() => {
    // Load server-backed sessions after mount; state changes after the request resolves.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);
  async function change(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setError("");
    try {
      await api("/auth/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: form.get("current"),
          new_password: form.get("next"),
        }),
      });
      setMessage("Password changed. Sign in again to continue.");
      setTimeout(() => router.replace("/login"), 1000);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Password update failed.");
    }
  }
  async function revoke(id: string) {
    try {
      await api(`/auth/sessions/${id}`, { method: "DELETE" });
      await load();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not revoke session.",
      );
    }
  }
  return (
    <main className="settings-shell">
      <header>
        <Link href="/dashboard">← Dashboard</Link>
        <h1>Security</h1>
        <p>Change your password and manage active sessions.</p>
      </header>
      <nav className="settings-tabs">
        <Link href="/settings/profile">Profile</Link>
        <Link className="selected" href="/settings/security">
          Security
        </Link>
      </nav>
      <form className="settings-card" onSubmit={change}>
        <h2>Change password</h2>
        <label>
          Current password
          <input
            name="current"
            type="password"
            required
            autoComplete="current-password"
          />
        </label>
        <label>
          New password
          <input
            name="next"
            type="password"
            minLength={12}
            required
            autoComplete="new-password"
          />
          <small>12+ characters with upper/lowercase, number and symbol.</small>
        </label>
        {error && (
          <p role="alert" className="form-error">
            {error}
          </p>
        )}
        {message && (
          <p role="status" className="form-success">
            {message}
          </p>
        )}
        <button className="primary-button">Update password</button>
      </form>
      <section className="settings-card">
        <h2>Active sessions</h2>
        {sessions.length === 0 ? (
          <p>No active sessions.</p>
        ) : (
          sessions.map((s) => (
            <div className="session-item" key={s.id}>
              <div>
                <b>Signed in</b>
                <small>{new Date(s.created_at).toLocaleString()}</small>
              </div>
              <button
                className="secondary-button"
                onClick={() => void revoke(s.id)}
              >
                Revoke
              </button>
            </div>
          ))
        )}
      </section>
    </main>
  );
}
