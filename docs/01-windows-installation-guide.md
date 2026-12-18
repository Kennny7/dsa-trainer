# 01. Windows Installation Guide (From Zero to Running)

This guide walks through setting up **DSA Trainer** on Windows 10 or Windows 11 (x64) assuming you are starting on a brand-new machine. Copy and paste each command into **Windows PowerShell**.

---

## Step 1: Install Required Developer Tools

Open PowerShell (press the Windows key, type `PowerShell`, press Enter) and run each block one by one.

### 1.1 Install Git

```powershell
winget install --id Git.Git -e --source winget
```

### 1.2 Install `uv` (Exclusive Python Package & Environment Manager)

DSA Trainer exclusively uses `uv` instead of `pip` or `poetry`.

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Close and reopen PowerShell, then confirm `uv` works:

```powershell
uv --version
```

Install Python 3.12 via `uv`:

```powershell
uv python install 3.12
```

### 1.3 Install Node.js (LTS) and Angular CLI

```powershell
winget install --id OpenJS.NodeJS.LTS -e --source winget
```

Restart PowerShell, verify Node and npm, then optionally install Angular CLI globally:

```powershell
node --version
npm --version
npm install -g @angular/cli
```

### 1.4 Install Docker Desktop (Required for PostgreSQL 17, Redis, and Sandbox)

```powershell
winget install --id Docker.DockerDesktop -e --source winget
```

1. Restart Windows if prompted by Docker Desktop (WSL 2 backend).
2. Launch **Docker Desktop** from the Start Menu and wait until the bottom status bar shows the engine is running.
3. Verify in PowerShell:

```powershell
docker --version
docker compose version
```

### 1.5 Install Rust & Tauri v2 Prerequisites (Required for Native Windows Desktop Build)

Only required if you want to run or package the native Windows `.exe`/`.msi` shell locally:

1. Install **Microsoft C++ Build Tools** (Desktop development with C++ workload):

```powershell
winget install --id Microsoft.VisualStudio.2022.BuildTools -e --override "--passive --wait --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
```

2. Install **Rust** via `rustup`:

```powershell
winget install --id Rustlang.Rustup -e --source winget
```

3. Restart PowerShell and verify:

```powershell
rustc --version
cargo --version
```

Windows 11 includes **Microsoft Edge WebView2 Runtime** by default. On older Windows 10 systems, install WebView2 from Microsoft's official WebView2 download page.

---

## Step 2: Clone and Configure the Project

```powershell
git clone <your-repository-url> dsa-trainer
Set-Location dsa-trainer
Copy-Item .env.example .env
```

Review `.env` if you want to customize database passwords, enable Codeforces/AtCoder, or point the AI Mentor at a different LLM endpoint. See [02-configuration-and-api-keys.md](02-configuration-and-api-keys.md).

---

## Step 3: Start Docker Infrastructure Services

Make sure Docker Desktop is running, then launch PostgreSQL 17, Redis 7.4, and the isolated Python sandbox container:

```powershell
docker compose up -d --build postgres redis sandbox
docker compose ps
```

All three containers should report `running` or `healthy`.

---

## Step 4: Start the FastAPI Backend Engine

```powershell
uv sync --python 3.12
uv run uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

Confirm the API is alive by opening `http://127.0.0.1:8000/api/v1/health/live` in your browser. It should return `{"status":"alive"}`.

---

## Step 5: Start the Angular 19 + Monaco IDE Frontend

Open a **second** PowerShell window inside the repository root:

```powershell
Set-Location frontend
npm install
npm start
```

Open `http://localhost:4200` to use the workbench immediately in your browser.

---

## Step 6: Launch as a Native Tauri v2 Windows Desktop App

In a PowerShell window inside the repository root (with the FastAPI backend running):

```powershell
npm install --global @tauri-apps/cli
tauri dev
```

To build a distributable Windows installer (`.msi` and NSIS `.exe`):

```powershell
tauri build
```

Generated installers appear under `src-tauri/target/release/bundle/`.

---

## Common Beginner Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `uv : command not found` | PowerShell window was opened before installing `uv` | Close and reopen PowerShell or add `%USERPROFILE%\.local\bin` to `PATH`. |
| `docker compose` fails to connect | Docker Desktop is not running yet | Open Docker Desktop and wait until the engine reports ready. |
| `PostgreSQL unreachable` in Health tab | Container not started or port `5432` already occupied | Stop any local Postgres service or change `POSTGRES_PORT` in `.env` and update `POSTGRES_DSN`. |
| `cargo` linker error on Windows | Missing Visual Studio C++ Build Tools | Re-run Visual Studio Build Tools installer with the C++ desktop workload selected. |
| No problems appear in Explorer | Offline network or provider disabled | Check internet access for Hugging Face Datasets Server API, or open Settings and click **Clear Redis Problem Cache**. |
