# 02. Configuration and API Keys

DSA Trainer reads configuration from a `.env` file at the repository root and also supports runtime overrides saved to PostgreSQL through the in-app **Settings, Providers & AI Endpoints** dialog.

---

## Step 1: Create Your `.env` File

From the project root in PowerShell:

```powershell
Copy-Item .env.example .env
```

Never commit `.env` to Git (it is already listed in `.gitignore`).

---

## Step 2: Database, Cache, and Sandbox Settings

| Variable | Default | Purpose |
| --- | --- | --- |
| `POSTGRES_DSN` | `postgresql+asyncpg://dsa_trainer_user:dsa_trainer_dev_password@127.0.0.1:5432/dsa_trainer` | Required PostgreSQL 17 connection string (SQLite is strictly disallowed). |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` | Redis 7.4 cache for external problem payloads. |
| `REDIS_CACHE_TTL_SECONDS` | `3600` | Cache lifetime in seconds for streamed problem listings and details. |
| `SANDBOX_MODE` | `docker_exec` | Choose `docker_exec` (recommended), `docker_ephemeral`, or `subprocess_restricted` (local dev fallback). |
| `SANDBOX_TIMEOUT_SECONDS` | `5.0` | Maximum allowed runtime per submission. |
| `SANDBOX_MEMORY_LIMIT_MB` | `256` | Maximum memory limit enforced inside the Linux Docker sandbox container. |

---

## Step 3: Problem Source Providers

No problem JSON/CSV datasets are bundled inside this repository. Every problem is streamed live from enabled external plugins and cached in Redis:

### Hugging Face Datasets API (Default Free)

```env
ENABLE_HUGGINGFACE_PROVIDER=true
HUGGINGFACE_API_TOKEN=
HUGGINGFACE_PRIMARY_DATASET=newfacade/LeetCodeDataset
HUGGINGFACE_FALLBACK_DATASET=greengerong/leetcode
```

Anonymous streaming works out of the box. Add a free read-only Hugging Face token if you encounter public API rate limits.

### Codeforces and AtCoder (Optional Free Toggles)

```env
ENABLE_CODEFORCES_PROVIDER=false
CODEFORCES_API_BASE_URL=https://codeforces.com/api

ENABLE_ATCODER_PROVIDER=false
ATCODER_KENKOOOO_BASE_URL=https://kenkoooo.com/atcoder/resources
```

You can also toggle these live inside **Settings -> Problem Providers**.

### Paid / Private Adapters (Optional)

```env
ENABLE_LEETCODE_SESSION_PROVIDER=false
LEETCODE_SESSION_KEY=
LEETCODE_CSRF_TOKEN=

ENABLE_CUSTOM_PROBLEM_API=false
CUSTOM_PROBLEM_API_URL=
CUSTOM_PROBLEM_API_KEY=
```

---

## Step 4: Configuring the AI Interview Mentor

DSA Trainer supports six mentor backends controlled by `AI_MENTOR_PROVIDER`:

- `openai_compatible` (default) — Any server exposing OpenAI Chat Completions (`/v1/chat/completions`), such as `llama.cpp`, `vLLM`, `SGLang`, `LM Studio`, `OpenRouter`, `Groq`, or `Together`.
- `openai` — Official OpenAI API (`OPENAI_API_KEY`, `OPENAI_MODEL`).
- `anthropic` — Native Anthropic Claude Messages API (`ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`).
- `gemini` — Google Gemini REST API (`GEMINI_API_KEY`, `GEMINI_MODEL`).
- `ollama` — Local Ollama server (`OLLAMA_BASE_URL`, `OLLAMA_MODEL`).
- `offline_socratic` — Built-in deterministic interviewer checklist (works with zero network access).

### Automatic `/v1` Base URL Normalization

When using `openai_compatible`, you can enter either a root host URL or a full versioned URL. DSA Trainer automatically normalizes the path:

| You Enter | Normalized Request Base |
| --- | --- |
| `http://10.210.8.63:8080` | `http://10.210.8.63:8080/v1` |
| `http://10.210.8.154:8080/` | `http://10.210.8.154:8080/v1` |
| `http://10.210.8.206:8080/v1` | `http://10.210.8.206:8080/v1` |
| `http://10.210.8.63:8080/v1/chat/completions` | `http://10.210.8.63:8080/v1` |
| `https://openrouter.ai/api/v1` | `https://openrouter.ai/api/v1` |

### Built-In Self-Hosted Presets

Three OpenAI-compatible presets are pre-registered in `backend/app/core/configuration.py` and selectable directly inside the AI Mentor drawer or Settings dialog:

1. **Qwen 3.6 35B-A3B MoE (IQ3_M)** — `http://10.210.8.63:8080` (`HauhauCS/Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive:IQ3_M`)
2. **Gemma 4 26B-A4B IT QAT (Q4_0)** — `http://10.210.8.154:8080` (`google/gemma-4-26B-A4B-it-qat-q4_0`)
3. **GPT-OSS 20B (MXFP4)** — `http://10.210.8.206:8080` (`HauhauCS/GPT-OSS-20B-Uncensored-HauhauCS-Aggressive:MXFP4`)

If you host your models on different hardware or a cloud gateway, simply change `OPENAI_COMPATIBLE_BASE_URL` and `OPENAI_COMPATIBLE_MODEL` in `.env`, set `CUSTOM_LLM_PRESETS_JSON`, or click **Test Connection** inside **Settings -> AI Mentor & Presets**.
