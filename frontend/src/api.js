// Single place that knows where the FRIDAY backend lives.
// Override with VITE_API_BASE_URL (e.g. for a non-default port).
// If the backend was started with FRIDAY_API_TOKEN, set the matching
// VITE_FRIDAY_TOKEN so requests are authenticated.
// In the Electron shell the preload bridge injects the per-session
// base URL + token; in plain browser dev the Vite env vars are used.
const bridge = typeof window !== "undefined" ? window.fridayAPI : undefined;

const API_BASE =
  bridge?.apiBase ||
  import.meta.env.VITE_API_BASE_URL ||
  "http://127.0.0.1:8000";

const token = bridge?.token || import.meta.env.VITE_FRIDAY_TOKEN || "";

export function apiFetch(path, options = {}) {
  const headers = { ...options.headers };
  if (token) headers["X-Friday-Token"] = token;
  return fetch(`${API_BASE}${path}`, { ...options, headers });
}

export { API_BASE };
