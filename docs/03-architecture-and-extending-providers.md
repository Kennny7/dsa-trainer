# 03. Architecture and Extending Providers

This document explains how the desktop shell, frontend IDE, FastAPI engine, containerized services, and plugin architecture collaborate.

---

## Stack Communication Flow

1. **Tauri v2 Desktop Shell (`src-tauri/`)** hosts the compiled Angular 19 browser bundle (`../frontend/dist/frontend/browser`) inside Windows WebView2 with an explicit Content Security Policy allowing local REST/WebSocket calls to `127.0.0.1:8000`.
2. **Angular 19 Frontend (`frontend/`)** manages reactive workspace state with Signals (`WorkspaceStateService`, `ThemeService`), integrates Monaco Editor using local bundled `/vs` assets (zero CDN dependency), and uses native `<dialog>` elements for Onboarding and Settings.
3. **FastAPI Backend (`backend/app/`)** exposes versioned REST endpoints under `/api/v1` and WebSocket execution streaming at `/api/v1/executions/ws`.
4. **Docker Compose Services (`docker-compose.yml`)**:
   - **PostgreSQL 17:** Authoritative persistence for user profiles, onboarding goals, code snapshots, submissions, AST reports, execution metrics, SM-2 schedules, and mentor chat history.
   - **Redis 7.4:** Caches external problem listings and problem details keyed by SHA-256 query fingerprints.
   - **Sandbox Container:** Runs `backend/scripts/sandbox_entrypoint.py` as an unprivileged user with `--network=none`, `read_only` root filesystem, `cap_drop: ALL`, `pids_limit: 64`, and memory limits.

---

## Key Backend Subsystems

- `backend/app/services/ast_analyzer.py`: Parses user Python with `ast.parse(...)`, evaluates parameter and return annotation ratios (including PEP 585/604 syntax), detects OOP vs Procedural vs Functional idioms, estimates Big-O time/space complexity from loop nesting and recursion/memoization patterns, and flags single-letter variables outside 2D matrix coordinate loops (`i`, `j`).
- `backend/app/services/sandbox_runner.py`: Invokes `docker exec` on the running sandbox container (or ephemeral `docker run`, or restricted local subprocess fallback with import validation).
- `backend/app/services/ai_mentor.py`: Applies Socratic prompt stages (1-5), normalizes OpenAI-compatible base URLs to `/v1`, routes requests across self-hosted/cloud backends, and gracefully falls back to deterministic Socratic coaching when an endpoint is offline.
- `backend/app/services/spaced_repetition.py`: Implements SuperMemo-2 scheduling intervals and role-track topic priority weights.

---

## How to Add a New Problem Provider Plugin

1. **Create a plugin class** inside `backend/app/services/providers/my_provider.py` inheriting from `ProblemProviderPlugin`:

```python
from app.schemas.api_schemas import ProblemDetail, ProblemSummary
from app.services.providers.base_provider import ProblemProviderPlugin


class MyCustomCompanyProvider(ProblemProviderPlugin):
    provider_name = "my_company"

    async def list_problems(
        self,
        topic_filter: str | None = None,
        difficulty_filter: str | None = None,
        search_query: str | None = None,
        limit: int = 30,
        offset: int = 0,
    ) -> tuple[list[ProblemSummary], int, list[str]]:
        # Fetch problems asynchronously via httpx and normalize into ProblemSummary objects.
        return [], 0, []

    async def fetch_problem_detail(self, external_id: str) -> ProblemDetail | None:
        # Fetch full problem statement, starter code, and TestCaseDefinition items.
        return None
```

2. **Register it** inside `build_active_problem_providers()` in `backend/app/services/providers/provider_registry.py`.
3. **Add configuration flags** to `ApplicationSettings` (`configuration.py`), `EffectiveRuntimeConfiguration` (`runtime_settings.py`), and `.env.example`.
4. **Expose a toggle** inside `settings_modal_dialog.component.ts` so users can turn the provider on or off at runtime (Redis problem cache invalidates automatically when provider toggles change).
5. **Add unit tests** in `backend/tests/test_providers_and_cache.py` and verify with `uv run ruff check backend` and `uv run pytest -v`.
