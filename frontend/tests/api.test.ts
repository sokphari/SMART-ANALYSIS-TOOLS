import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../lib/api";

afterEach(() => vi.restoreAllMocks());

describe("API client", () => {
  it("includes credentials and the CSRF cookie on state-changing requests", async () => {
    Object.defineProperty(document, "cookie", { configurable: true, value: "smarttrade_csrf=token123" });
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(({ ok: true, status: 200, json: async () => ({ ok: true }) } as unknown as Response));
    await api("/users/me", { method: "PATCH", body: JSON.stringify({ name: "A User" }) });
    const options = fetchMock.mock.calls[0][1] as RequestInit;
    expect(options.credentials).toBe("include");
    expect(new Headers(options.headers).get("X-CSRF-Token")).toBe("token123");
  });

  it("surfaces server error messages without exposing internals", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(({ ok: false, status: 401, json: async () => ({ error: { message: "Authentication required." } }) } as unknown as Response));
    await expect(api("/auth/me")).rejects.toThrow("Authentication required.");
  });
});
