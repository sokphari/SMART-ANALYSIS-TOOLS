"use client";
import { useEffect } from "react";

export default function ErrorBoundary({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("frontend.route_error", {
      message: error.message,
      digest: error.digest,
    });
  }, [error]);
  return (
    <main className="loading-shell">
      <section className="auth-card">
        <h1>Something went wrong</h1>
        <p className="muted">
          The page could not be loaded. Your account and settings are unchanged.
        </p>
        <button className="primary-button" onClick={() => reset()}>
          Try again
        </button>
      </section>
    </main>
  );
}
