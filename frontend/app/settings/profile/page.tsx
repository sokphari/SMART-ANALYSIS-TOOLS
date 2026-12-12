"use client";
import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "../../../lib/api";
import { useApp } from "../../../providers/app-context";

type Settings = {
  timezone: string;
  language: "en" | "km";
  theme: "dark" | "light";
  default_symbol: string;
  default_timeframe: string;
};
export default function ProfileSettings() {
  const router = useRouter();
  const { setLocale, setTheme } = useApp();
  const [data, setData] = useState<Settings>();
  const [name, setName] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    Promise.all([
      api<{ user: { name: string } }>("/auth/me"),
      api<Settings>("/settings"),
    ])
      .then(([profile, prefs]) => {
        setName(profile.user.name);
        setData(prefs);
      })
      .catch(() => router.replace("/login"));
  }, [router]);
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!data) return;
    setError("");
    setMessage("");
    try {
      await api("/users/me", {
        method: "PATCH",
        body: JSON.stringify({ name }),
      });
      const saved = await api<Settings>("/settings", {
        method: "PATCH",
        body: JSON.stringify(data),
      });
      setData(saved);
      setLocale(saved.language);
      setTheme(saved.theme);
      setMessage("Profile settings saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save settings.");
    }
  }
  if (!data) return <main className="loading-shell">Loading profile…</main>;
  return (
    <main className="settings-shell">
      <header>
        <Link href="/dashboard">← Dashboard</Link>
        <h1>Profile settings</h1>
        <p>Manage your personal workspace preferences.</p>
      </header>
      <nav className="settings-tabs">
        <Link className="selected" href="/settings/profile">
          Profile
        </Link>
        <Link href="/settings/security">Security</Link>
      </nav>
      <form className="settings-card" onSubmit={submit}>
        <label>
          Full name
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            minLength={2}
            required
          />
        </label>
        <label>
          Language
          <select
            value={data.language}
            onChange={(e) =>
              setData({
                ...data,
                language: e.target.value as Settings["language"],
              })
            }
          >
            <option value="en">English</option>
            <option value="km">ខ្មែរ (Khmer)</option>
          </select>
        </label>
        <label>
          Timezone
          <input
            value={data.timezone}
            onChange={(e) => setData({ ...data, timezone: e.target.value })}
            required
          />
        </label>
        <label>
          Theme
          <select
            value={data.theme}
            onChange={(e) =>
              setData({ ...data, theme: e.target.value as Settings["theme"] })
            }
          >
            <option value="dark">Dark</option>
            <option value="light">Light</option>
            
          </select>
        </label>
        <label>
          Default symbol
          <input
            value={data.default_symbol}
            onChange={(e) =>
              setData({ ...data, default_symbol: e.target.value })
            }
          />
        </label>
        <label>
          Default timeframe
          <select
            value={data.default_timeframe}
            onChange={(e) =>
              setData({ ...data, default_timeframe: e.target.value })
            }
          >
            {["M1", "M5", "M15", "M30", "H1", "H4", "D1"].map((tf) => (
              <option key={tf}>{tf}</option>
            ))}
          </select>
        </label>
        {message && (
          <p role="status" className="form-success">
            {message}
          </p>
        )}
        {error && (
          <p role="alert" className="form-error">
            {error}
          </p>
        )}
        <button className="primary-button">Save preferences</button>
      </form>
    </main>
  );
}
