// Restricted preload bridge: the renderer gets exactly two frozen values
// (API base URL + per-session token) and nothing else — no Node, no ipc
// surface, no filesystem access. Values arrive via additionalArguments
// set by the main process at window creation.
const { contextBridge } = require("electron");

function argValue(prefix) {
  const found = process.argv.find((a) => a.startsWith(prefix));
  return found ? found.slice(prefix.length) : "";
}

contextBridge.exposeInMainWorld("fridayAPI", {
  apiBase: argValue("--friday-api-base="),
  token: argValue("--friday-token="),
});
