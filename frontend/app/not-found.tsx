import Link from "next/link";
export default function NotFound() {
  return (
    <main className="loading-shell">
      <section className="auth-card">
        <h1>Page not found</h1>
        <p className="muted">This area may not be implemented yet.</p>
        <Link href="/dashboard">Return to overview</Link>
      </section>
    </main>
  );
}
