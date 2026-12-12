const base = process.env.NEXT_PUBLIC_API_URL || "/api/v1";
let refreshInFlight: Promise<Response> | null = null;

export function csrfToken(): string {
  if (typeof document === "undefined") return "";
  return (
    document.cookie
      .split("; ")
      .find((part) => part.startsWith("smarttrade_csrf="))
      ?.split("=")
      .slice(1)
      .join("=") ?? ""
  );
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const send = async (url: string, request: RequestInit) => {
    const headers = new Headers(request.headers);
    headers.set("Content-Type", "application/json");
    if (
      request.method &&
      !["GET", "HEAD", "OPTIONS"].includes(request.method.toUpperCase())
    )
      headers.set("X-CSRF-Token", csrfToken());
    return fetch(url, {
      ...request,
      headers,
      credentials: "include",
      cache: "no-store",
    });
  };
  let response = await send(`${base}${path}`, init);
  const isAuthEntry = [
    "/auth/login",
    "/auth/register",
    "/auth/refresh",
  ].includes(path);
  if (response.status === 401 && !isAuthEntry && path !== "/auth/logout") {
    refreshInFlight ??= (async () => {
      const startedAt = Date.now();
      const rotate = async () => {
        let previousRotation = 0;
        try { previousRotation = Number(localStorage.getItem("smarttrade-refresh-time") || 0); } catch { /* Storage is optional. */ }
        if (previousRotation > startedAt) return new Response(null, { status: 204 });
        const result = await send(`${base}/auth/refresh`, { method: "POST" });
        if (result.ok) {
          try { localStorage.setItem("smarttrade-refresh-time", String(Date.now())); } catch { /* Cookie auth does not depend on storage. */ }
        }
        return result;
      };
      try {
        if (typeof navigator !== "undefined" && "locks" in navigator) return await navigator.locks.request("smarttrade-session-refresh", rotate);
        return await rotate();
      } finally {
        refreshInFlight = null;
      }
    })();
    const refresh = await refreshInFlight;
    if (refresh.ok) response = await send(`${base}${path}`, init);
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok)
    throw new Error(
      body?.error?.message || "The request could not be completed.",
    );
  return body as T;
}
