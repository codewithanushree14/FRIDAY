# FRIDAY — Product Requirements Document (summary)

## Vision
A local-first personal AI assistant for the user's own desktop: fast
deterministic actions for everyday commands, a local LLM for conversation,
persistent memory/reminders, and voice — without sending private data to
hosted services or letting a model actuate the machine unsupervised.

## Users
Single owner/operator on their own Windows/macOS/Linux desktop.

## Core requirements (status at this release)
1. Chat with local model + deterministic commands — ✅
2. Approve-before-act for gated actions (file open) — ✅ agent tasks
3. Persistent memories & reminders surviving restarts — ✅ SQLite
4. Reminders fire with the browser closed (backend running) — ✅ scheduler
5. Voice input (push-to-talk) + optional offline wake word — ✅/◐
6. Permission visibility & time-boxed grants — ✅ API; UI panel pending
7. System telemetry — ✅ real psutil data, all platforms
8. Local document search with citations — ✅ text files
9. External integrations (GitHub/Gmail/Calendar/Drive) — ⏸ BLOCKED on
   user OAuth credentials + consent flow implementation
10. Packaged desktop app with installer/signing — ⏸ Electron scaffold ✅,
    packaging BLOCKED on signing certificates

## Non-goals
Unattended arbitrary shell/desktop control; credential harvesting; silent
cloud sync; multi-user server hosting.

## Success metrics (to measure, not assumed)
Task completion accuracy per command; wake-word false positives/hour;
speech end-to-end latency; reminder delivery reliability across restarts.
