"""API integration tests covering health, GEO overview, prompts, gaps, briefs, citations, ranks, content gaps, settings, and CSV exports."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config as app_config


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["mode"] == "demo"
    assert data["counts"]["prompts"] == 40
    assert data["counts"]["ai_runs"] == 1280
    assert data["counts"]["keywords"] == 60
    assert data["counts"]["serp_ranks"] == 5400


def test_overview_endpoint(client: TestClient) -> None:
    resp = client.get("/api/overview")
    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "demo"
    assert data["target_brand"] == "Solis & Cove"
    assert 0 < data["kpis"]["ai_visibility_score"] <= 100
    assert len(data["sov_by_engine"]) == 4
    assert len(data["visibility_trend"]) == 8
    assert len(data["brand_leaderboard"]) == 6

    # Engine filter
    filtered = client.get("/api/overview?engine=perplexity")
    assert filtered.status_code == 200
    assert len(filtered.json()["sov_by_engine"]) == 1


def test_prompts_crud_and_runs(client: TestClient) -> None:
    resp = client.get("/api/prompts")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 40
    first = body["items"][0]
    assert set(first["engines"].keys()) == {"chatgpt", "perplexity", "gemini", "claude"}

    # Inspect runs for first prompt
    runs_resp = client.get(f"/api/prompts/{first['prompt_id']}/runs")
    assert runs_resp.status_code == 200
    runs_data = runs_resp.json()
    assert len(runs_data["runs"]) == 32  # 4 engines x 8 weeks
    assert len(runs_data["runs"][0]["answer_text"]) > 50
    assert len(runs_data["runs"][0]["citations"]) >= 1

    # Create & soft-delete a custom prompt
    create_resp = client.post(
        "/api/prompts",
        json={"text": "best waterproof rose gold bangle", "intent": "commercial", "product_line": "Bracelets & Anklets", "tags": ["test"]},
    )
    assert create_resp.status_code == 200
    created_id = create_resp.json()["id"]

    del_resp = client.delete(f"/api/prompts/{created_id}")
    assert del_resp.status_code == 200


def test_gaps_and_content_brief(client: TestClient) -> None:
    gaps_resp = client.get("/api/gaps?brand=Solis%20%26%20Cove")
    assert gaps_resp.status_code == 200
    gaps_data = gaps_resp.json()
    assert gaps_data["total"] > 0
    sample_prompt_id = gaps_data["gaps"][0]["prompt_id"]
    assert len(gaps_data["gaps"][0]["cited_pages"]) >= 1

    brief_resp = client.post("/api/brief", json={"prompt_id": sample_prompt_id})
    assert brief_resp.status_code == 200
    brief = brief_resp.json()["brief"]
    assert brief["recommended_h1"]
    assert len(brief["outline"]) >= 4
    assert len(brief["key_entities_to_include"]) >= 5


def test_citations_leaderboard(client: TestClient) -> None:
    resp = client.get("/api/citations")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_domains"] >= 10
    assert len(data["by_page_type"]) >= 4
    assert len(data["items"][0]["top_urls"]) >= 1

    excl = client.get("/api/citations?exclude_own=true")
    assert excl.status_code == 200
    assert all(not item["is_own_domain"] for item in excl.json()["items"])


def test_ranks_and_history(client: TestClient) -> None:
    resp = client.get("/api/ranks")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 60
    assert data["summary"]["winners_30d"] > 0
    assert data["summary"]["losers_30d"] > 0
    first_kw = data["items"][0]
    assert len(first_kw["sparkline"]) >= 15

    hist_resp = client.get(f"/api/ranks/{first_kw['keyword_id']}/history")
    assert hist_resp.status_code == 200
    assert len(hist_resp.json()["history"]) == 90

    winners = client.get("/api/ranks?filter=winners").json()
    assert all(item["delta_30d"] > 0 for item in winners["items"])


def test_content_gaps_and_cached_analyze(client: TestClient) -> None:
    resp = client.get("/api/content/gaps")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["gaps"]) >= 4
    assert len(data["crawled_pages"]) >= 6

    # Analyze using pre-seeded cached pages (no external network required)
    analyze_resp = client.post(
        "/api/content/analyze",
        json={
            "own_url": "https://solisandcove.com/pages/waterproof-pvd-gold-guide",
            "competitor_url": "https://www.byrdie.com/best-waterproof-jewelry-brands-8421094",
            "force_refresh": False,
        },
    )
    assert analyze_resp.status_code == 200
    result = analyze_resp.json()
    assert result["competitor_domain"] == "byrdie.com"
    assert len(result["missing_headings"]) >= 1
    assert len(result["missing_keywords"]) >= 1


def test_settings_and_env_masking(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    temp_env = tmp_path / ".env"
    monkeypatch.setattr(app_config, "ENV_FILE", temp_env)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    resp = client.get("/api/settings")
    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "demo"
    assert len(data["integrations"]) >= 8

    # Save a dummy key to temp .env and verify it is masked on read
    save_resp = client.post("/api/settings/env", json={"updates": {"OPENAI_API_KEY": "sk-test-1234567890abcdef"}})
    assert save_resp.status_code == 200
    openai_int = next(i for i in save_resp.json()["integrations"] if i["id"] == "openai")
    assert openai_int["configured"] is True
    masked = openai_int["keys"]["OPENAI_API_KEY"]["masked"]
    assert "sk-t" in masked and "cdef" in masked and "•" in masked
    assert "1234567890" not in masked

    # Clean up env var
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


@pytest.mark.parametrize("dataset", ["prompts", "gaps", "citations", "ranks", "content_gaps", "sov"])
def test_csv_exports(client: TestClient, dataset: str) -> None:
    resp = client.get(f"/api/export/{dataset}")
    assert resp.status_code == 200
    assert "text/csv" in resp.headers["content-type"]
    assert "open-geo-seo-" in resp.headers.get("content-disposition", "")
    lines = [ln for ln in resp.text.splitlines() if ln.strip()]
    assert len(lines) >= 2  # header + at least 1 data row


def test_invalid_date_queries_return_400(client: TestClient) -> None:
    for url in (
        "/api/overview?start_date=not-a-date",
        "/api/overview?end_date=2026-99-99",
        "/api/overview?start_date=2026-12-31&end_date=2026-01-01",
        "/api/citations?start_date=bad-date",
        "/api/citations?end_date=bad-date",
        "/api/ranks/kw-001/history?start_date=bad-date",
        "/api/ranks/kw-001/history?end_date=bad-date",
    ):
        resp = client.get(url)
        assert resp.status_code == 400, f"Expected 400 for {url}, got {resp.status_code}"
        assert "detail" in resp.json()


def test_whitespace_and_malformed_payloads_return_4xx(client: TestClient) -> None:
    assert client.post("/api/prompts", json={"text": "   "}).status_code == 422
    assert client.post("/api/ranks/keywords", json={"keyword": "   "}).status_code == 422
    assert client.put("/api/settings/brands", json={"brands": [{"name": "   ", "domains": []}]}).status_code == 422
    assert client.post("/api/content/analyze", json={"own_url": "    ", "competitor_url": "http://"}).status_code == 422
    assert (
        client.post(
            "/api/content/analyze",
            json={"own_url": "not a url !!!", "competitor_url": "https://example.com"},
        ).status_code
        == 422
    )
    assert client.post("/api/settings/env", json={"updates": {}}).status_code == 400
    assert client.post("/api/settings/env", json={"updates": {"UNKNOWN_KEY": "123"}}).status_code == 400


def test_delete_missing_resources_return_404(client: TestClient) -> None:
    assert client.delete("/api/prompts/does-not-exist").status_code == 404
    assert client.delete("/api/ranks/keywords/does-not-exist").status_code == 404


def test_duplicate_brand_ids_rejected_without_data_loss(client: TestClient) -> None:
    before = client.get("/api/settings").json()["brands"]
    assert len(before) == 6

    resp = client.put(
        "/api/settings/brands",
        json={
            "brands": [
                {"id": "dup-id", "name": "Brand A", "domains": ["a.com"], "is_primary": True},
                {"id": "dup-id", "name": "Brand B", "domains": ["b.com"], "is_primary": False},
            ]
        },
    )
    assert resp.status_code == 400
    assert "Duplicate brand id" in resp.json()["detail"]

    after = client.get("/api/settings").json()["brands"]
    assert len(after) == 6


def test_prompts_status_counts_stable_under_gap_filter(client: TestClient) -> None:
    all_resp = client.get("/api/prompts").json()
    won_resp = client.get("/api/prompts?gap_status=won").json()
    assert all_resp["status_counts"]["all"] == 40
    assert won_resp["status_counts"] == all_resp["status_counts"]
    assert won_resp["status_counts"]["competitor_gap"] > 0
    assert won_resp["total"] == won_resp["status_counts"]["won"]


def test_openapi_title_uses_open_geo_seo(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    assert spec["info"]["title"].startswith("Open GEO/SEO")


def test_all_demo_cited_urls_are_analyzable_offline(client: TestClient) -> None:
    targets = client.get("/api/content/gaps").json()["suggested_targets"]
    assert len(targets) >= 10
    first_target = targets[0]["url"]
    resp = client.post(
        "/api/content/analyze",
        json={
            "own_url": "https://solisandcove.com/pages/waterproof-pvd-gold-guide",
            "competitor_url": first_target,
            "force_refresh": False,
        },
    )
    assert resp.status_code == 200
    assert resp.json()["competitor_url"] == first_target
