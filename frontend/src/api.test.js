import { afterEach, describe, expect, test, vi } from "vitest";
import { API_BASE, apiFetch } from "./api";

afterEach(() => {
  vi.restoreAllMocks();
  delete window.fridayAPI;
});

describe("apiFetch", () => {
  test("defaults to the loopback backend base URL", () => {
    expect(API_BASE).toBe("http://127.0.0.1:8000");
  });

  test("prefixes paths and passes options through", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue({ ok: true });
    await apiFetch("/health", { method: "GET" });
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/health",
      expect.objectContaining({ method: "GET" })
    );
  });

  test("adds the Electron bridge token header when present", async () => {
    window.fridayAPI = {
      apiBase: "http://127.0.0.1:9000",
      token: "bridge-token",
    };
    vi.resetModules();
    const fresh = await import("./api.js");
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue({ ok: true });
    await fresh.apiFetch("/memory");
    const [, options] = fetchMock.mock.calls[0];
    expect(options.headers["X-Friday-Token"]).toBe("bridge-token");
    expect(fetchMock.mock.calls[0][0]).toContain("127.0.0.1:9000");
  });
});
