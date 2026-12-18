<div align="center">
  <img src="docs/assets/app-icon.svg" alt="DSA Trainer Logo" width="96" height="96" />
  <h1>DSA Trainer</h1>
  <p><strong>Production-Grade Windows Desktop Python DSA &amp; Technical Interview Workbench</strong></p>
  <p>
    <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows%2010%2F11%20x64-2563EB?style=flat-square" />
    <img alt="Desktop" src="https://img.shields.io/badge/Shell-Tauri%20v2-38BDF8?style=flat-square" />
    <img alt="Frontend" src="https://img.shields.io/badge/Frontend-Angular%2019%20%2B%20Monaco-0F172A?style=flat-square" />
    <img alt="Backend" src="https://img.shields.io/badge/Backend-FastAPI%20%2B%20Python%203.12-15803D?style=flat-square" />
    <img alt="Package Manager" src="https://img.shields.io/badge/Python%20Manager-uv-64748B?style=flat-square" />
  </p>
</div>

---

## Overview

**DSA Trainer** is a native Windows desktop application built to train software engineers step-by-step in Python Data Structures and Algorithms (DSA) for top-tier technical interviews (Google, Meta, Python/Backend, AI/ML, and Data Engineering roles).

It combines a VS Code / Cursor-inspired Monaco IDE with real-time Python AST static analysis, isolated Dockerized test execution, PostgreSQL 17 persistence, Redis problem caching, pluggable external problem APIs, SM-2 spaced repetition, and a Socratic AI Interview Mentor compatible with both self-hosted OpenAI-compatible servers and major cloud providers.

## Architecture Preview

![DSA Trainer System Architecture](docs/assets/architecture-diagram.svg)

## Workspace Preview

![DSA Trainer Multi-Pane Workspace Wireframe](docs/assets/workspace-wireframe.svg)

## Feature Matrix

| Capability | Implementation |
| --- | --- |
| Desktop Shell | Tauri v2 (Rust) producing native Windows `.msi` and NSIS `.exe` installers |
| Frontend IDE | Angular 19 Standalone Components, Signals, strict TypeScript, Tailwind CSS, local offline Monaco Editor (`vs` bundled) |
| Themes | Full Dark Mode (default) and Light Mode plus System Default with `localStorage` persistence and FOUC prevention |
| Backend API | FastAPI + Uvicorn managed exclusively with `uv` (`pyproject.toml`, `uv.lock`) |
| Persistence | PostgreSQL 17 (profiles, goals, snapshots, submissions, execution metrics, SM-2 schedules, mentor history) — no SQLite |
| Caching | Redis 7.4 caching external problem API responses to reduce latency and avoid rate limits |
| Safe Execution | Isolated Docker sandbox container (`--network=none`, `read_only`, non-root) with restricted subprocess dev fallback |
| AST Analysis | Real-time typing style score, Procedural/OOP/Functional paradigm classification, OOP design hints, and Big-O complexity estimates |
| Problem Sources | Zero bundled datasets; streaming plugin architecture for Hugging Face Datasets Server, Codeforces, AtCoder/Kenkoooo, LeetCode Session, and Custom APIs |
| AI Mentor | Socratic 5-stage interviewer mode supporting OpenAI-compatible servers (with automatic `/v1` suffix normalization), OpenAI, Anthropic, Google Gemini, Ollama, and offline fallback |
| Study Engine | Adaptive onboarding tracks (SWE FAANG, Python/Backend, AI/ML, Data Engineer) + SuperMemo-2 spaced repetition |
| CI/CD | Automated GitHub Actions checks (`ruff`, `pytest`, Angular production build, Tauri Windows check) and tagged Windows release publishing |

## Quickstart (Windows PowerShell)

For a complete beginner-friendly walkthrough including installing every prerequisite from scratch, start with [01-windows-installation-guide.md](docs/01-windows-installation-guide.md).

```powershell
# 1. Copy environment template
Copy-Item .env.example .env

# 2. Start PostgreSQL 17, Redis 7.4, and isolated Python sandbox container
docker compose up -d --build postgres redis sandbox

# 3. Sync Python 3.12 dependencies with uv and start FastAPI backend
uv sync --python 3.12
uv run uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload

# 4. In a second PowerShell window, install and start Angular 19 frontend
Set-Location frontend
npm install
npm start
```

Open `http://localhost:4200` in your browser, or run the native desktop window with:

```powershell
npx tauri dev
```

## Documentation Index

1. [Windows Installation Guide](docs/01-windows-installation-guide.md) — Step-by-step PowerShell setup from a clean machine.
2. [Configuration and API Keys](docs/02-configuration-and-api-keys.md) — `.env` setup, problem source toggles, self-hosted `/v1` LLM presets, and cloud API keys.
3. [Architecture and Extending Providers](docs/03-architecture-and-extending-providers.md) — Stack communication flow and how to build a custom problem provider plugin.
4. [User Manual and Interview Strategy](docs/04-user-manual-and-interview-strategy.md) — IDE workflow, AST typing/paradigm guide, Socratic AI stages, and SM-2 study plan.

## Verification

```powershell
# Backend lint and test suite
uv run ruff check backend
uv run pytest -v

# Frontend strict typecheck and production build
Set-Location frontend
npm run typecheck
npm run build
```
