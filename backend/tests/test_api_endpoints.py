"""Integration-style API tests for FastAPI routers using TestClient."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_fastapi_application


def test_liveness_and_metadata_endpoints() -> None:
    application = create_fastapi_application()
    client = TestClient(application)

    live_response = client.get("/api/v1/health/live")
    assert live_response.status_code == 200
    assert live_response.json() == {"status": "alive"}

    presets_response = client.get("/api/v1/onboarding/presets")
    assert presets_response.status_code == 200
    assert len(presets_response.json()) >= 4

    mentor_presets_response = client.get("/api/v1/mentor/presets")
    assert mentor_presets_response.status_code == 200
    mentor_presets = mentor_presets_response.json()
    assert len(mentor_presets) == 3
    assert all(entry["normalized_base_url"].endswith("/v1") for entry in mentor_presets)


def test_ast_endpoint_and_masked_settings() -> None:
    application = create_fastapi_application()
    client = TestClient(application)

    ast_response = client.post(
        "/api/v1/executions/analyze-ast",
        json={
            "source_code": (
                "def compute_total(values: list[int]) -> int:\n"
                "    return sum(values)\n"
            ),
            "problem_title": "Array Sum",
            "problem_tags": ["array"],
        },
    )
    assert ast_response.status_code == 200
    report = ast_response.json()
    assert report["syntax_valid"] is True
    assert report["typing_style"] == "Statically Typed"

    settings_response = client.get("/api/v1/settings")
    assert settings_response.status_code == 200
    settings_json = settings_response.json()
    assert "openai_api_key" not in settings_json
    assert "openai_api_key_configured" in settings_json
    assert settings_json["openai_compatible_normalized_base_url"].endswith("/v1")
