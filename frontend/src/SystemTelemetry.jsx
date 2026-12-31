import { useState, useEffect } from "react";
import { apiFetch } from "./api";

export default function SystemTelemetry() {
  const [info, setInfo] = useState(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let active = true;
    let timer;
    const controller = new AbortController();

    async function fetchSystemInfo() {
      try {
        const response = await apiFetch("/system", {
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error("Telemetry unavailable");
        }

        const data = await response.json();

        if (active) {
          setInfo(data);
          setError(false);
        }
      } catch {
        if (active) setError(true);
      } finally {
        if (active) {
          timer = setTimeout(fetchSystemInfo, 3000);
        }
      }
    }

    fetchSystemInfo();

    return () => {
      active = false;
      controller.abort();
      clearTimeout(timer);
    };
  }, []);

  if (error) return <p>Telemetry unavailable</p>;
  if (!info) return <p>Loading system data...</p>;

  return (
    <div className="telemetry-metrics">
      <p>CPU: {info.cpu_usage}%</p>
      <p>RAM: {info.ram_usage}%</p>
      <p>Battery: {info.battery ?? "N/A"}%</p>
      <p>Disk: {info.disk_usage}%</p>
      <p>Free storage: {info.disk_free} GB</p>
      <p>Download: {info.download_speed} KB/s</p>
      <p>Upload: {info.upload_speed} KB/s</p>
    </div>
  );
}