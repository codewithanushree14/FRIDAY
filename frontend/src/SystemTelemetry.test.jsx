import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import SystemTelemetry from "./SystemTelemetry";

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe("SystemTelemetry", () => {
  test("shows loading, then real metrics from the API", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        cpu_usage: 12,
        ram_usage: 40,
        battery: null,
        charging: null,
        disk_usage: 55,
        disk_free: 100.5,
        download_speed: 10,
        upload_speed: 2,
      }),
    });
    render(<SystemTelemetry />);
    expect(screen.getByText(/Loading system data/)).toBeTruthy();
    await waitFor(() => expect(screen.getByText(/CPU: 12%/)).toBeTruthy());
    expect(screen.getByText(/Battery: N\/A%/)).toBeTruthy();
    expect(screen.getByText(/Download: 10 KB\/s/)).toBeTruthy();
  });

  test("shows unavailable state when the API fails", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("down"));
    render(<SystemTelemetry />);
    await waitFor(() =>
      expect(screen.getByText("Telemetry unavailable")).toBeTruthy()
    );
  });
});
