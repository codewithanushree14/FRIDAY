// FRIDAY desktop shell (Electron main process) — Phase 10 scaffold.
//
// Responsibilities: single-instance enforcement, per-session API token
// generation, backend (uvicorn) lifecycle on loopback, health-wait, and a
// hardened BrowserWindow (sandboxed renderer, context isolation, no Node
// integration, restricted preload). Packaging/signing is intentionally not
// configured here: electron-builder + code-signing certificates are a
// release step (see desktop/README.md).
const { app, BrowserWindow, dialog } = require("electron");
const crypto = require("node:crypto");
const http = require("node:http");
const path = require("node:path");
const fs = require("node:fs");
const { spawn } = require("node:child_process");

const REPO_ROOT = path.join(__dirname, "..");
const BACKEND_PORT = process.env.FRIDAY_BACKEND_PORT || "8000";
const API_BASE = `http://127.0.0.1:${BACKEND_PORT}`;

let backendProcess = null;
let mainWindow = null;

function pythonExecutable() {
  if (process.env.FRIDAY_PYTHON) return process.env.FRIDAY_PYTHON;
  const rel =
    process.platform === "win32"
      ? path.join(REPO_ROOT, ".venv", "Scripts", "python.exe")
      : path.join(REPO_ROOT, ".venv", "bin", "python");
  return rel;
}

function waitForHealth(timeoutMs = 30000) {
  const deadline = Date.now() + timeoutMs;
  return new Promise((resolve, reject) => {
    const attempt = () => {
      const req = http.get(`${API_BASE}/health`, (res) => {
        res.resume();
        if (res.statusCode === 200) resolve();
        else if (Date.now() < deadline) setTimeout(attempt, 500);
        else reject(new Error(`/health returned ${res.statusCode}`));
      });
      req.on("error", () => {
        if (Date.now() < deadline) setTimeout(attempt, 500);
        else reject(new Error("backend did not become healthy in time"));
      });
    };
    attempt();
  });
}

function startBackend(token) {
  const python = pythonExecutable();
  if (!fs.existsSync(python)) {
    throw new Error(
      `Python environment not found at ${python}. ` +
        "Create it: python -m venv .venv && pip install -r backend/requirements.txt"
    );
  }
  backendProcess = spawn(
    python,
    ["-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", BACKEND_PORT],
    {
      cwd: REPO_ROOT,
      env: { ...process.env, FRIDAY_API_TOKEN: token },
      stdio: "ignore",
      windowsHide: true,
    }
  );
  backendProcess.on("error", (err) => {
    dialog.showErrorBox("FRIDAY backend failed to start", String(err));
  });
}

function stopBackend() {
  if (backendProcess && !backendProcess.killed) {
    backendProcess.kill();
    backendProcess = null;
  }
}

function createWindow(token) {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 820,
    title: "FRIDAY",
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      additionalArguments: [
        `--friday-api-base=${API_BASE}`,
        `--friday-token=${token}`,
      ],
    },
  });
  mainWindow.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  const devUrl = process.env.FRIDAY_DEV_URL;
  if (devUrl) {
    mainWindow.loadURL(devUrl);
  } else {
    mainWindow.loadFile(path.join(REPO_ROOT, "frontend", "dist", "index.html"));
  }
  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });

  app.whenReady().then(async () => {
    const token = crypto.randomBytes(32).toString("hex");
    try {
      startBackend(token);
      await waitForHealth();
    } catch (err) {
      dialog.showErrorBox(
        "FRIDAY backend failed to start",
        `${err.message}\n\nCheck Python/Ollama setup in README.md.`
      );
      app.quit();
      return;
    }
    createWindow(token);
  });

  app.on("window-all-closed", () => app.quit());
  app.on("quit", stopBackend);
}
