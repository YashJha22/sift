import pytest
from fastapi.testclient import TestClient

from sift.app import _rate_buckets, app, safe_csv_cell

client: TestClient


@pytest.fixture(scope="module", autouse=True)
def _lifespan_client():
    global client
    with TestClient(app) as c:
        client = c
        yield


def test_health_and_security_headers():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in resp.headers["content-security-policy"]


def test_csv_formula_escaping():
    assert safe_csv_cell("=CMD|' /C calc'!A0") == "'=CMD|' /C calc'!A0"
    assert safe_csv_cell("normal text") == "normal text"


def test_rate_limit_enforced(monkeypatch):
    _rate_buckets.clear()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr("sift.app.RATE_LIMIT_MAX", 2)

    payload = {"prompt": "Please kindly summarize this message in JSON format."}
    ids = []
    for _ in range(2):
        r = client.post("/api/optimize", json=payload)
        assert r.status_code == 200
        ids.append(r.json()["id"])

    blocked = client.post("/api/optimize", json=payload)
    assert blocked.status_code == 429

    for run_id in ids:
        client.delete(f"/api/history/{run_id}")
    _rate_buckets.clear()


def test_optimize_history_delete_and_export(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    prompt = (
        "You are a helpful assistant. Please kindly summarize this ticket in order to "
        'return ONLY valid JSON with keys "summary" and "priority" under 20 words.'
    )
    resp = client.post(
        "/api/optimize",
        json={"prompt": prompt, "monthly_calls": 20_000, "model_preset": "gpt-4o"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["tokens_saved"] > 0
    assert body["constraints"]["score_pct"] == 100.0
    run_id = body["id"]

    hist = client.get("/api/history")
    assert hist.status_code == 200
    assert any(r["id"] == run_id for r in hist.json()["runs"])

    csv_resp = client.get("/api/export")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "monthly_usd_saved" in csv_resp.text

    del_resp = client.delete(f"/api/history/{run_id}")
    assert del_resp.status_code == 200
    assert del_resp.json() == {"deleted": run_id}


def test_verify_parity_offline(monkeypatch):
    _rate_buckets.clear()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    resp = client.post(
        "/api/verify",
        json={
            "original_prompt": 'Please kindly return ONLY valid JSON with key "status".',
            "optimized_prompt": 'Return ONLY valid JSON with key "status".',
            "sample_input": "Order 123 shipped.",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["mode"] == "offline-constraints"
    assert body["similarity_pct"] == 100.0


def test_whitespace_only_prompt_rejected():
    _rate_buckets.clear()
    resp = client.post("/api/optimize", json={"prompt": "            "})
    assert resp.status_code == 422


def test_custom_404_page():
    html_resp = client.get("/does-not-exist")
    assert html_resp.status_code == 404
    assert "text/html" in html_resp.headers["content-type"]
    assert "sifted out" in html_resp.text

    api_resp = client.get("/api/does-not-exist")
    assert api_resp.status_code == 404
    assert "application/json" in api_resp.headers["content-type"]


def test_seo_and_legal_routes():
    assert client.get("/robots.txt").status_code == 200
    assert "Sitemap:" in client.get("/robots.txt").text
    assert client.get("/sitemap.xml").status_code == 200
    assert client.get("/privacy").status_code == 200
    assert client.get("/terms").status_code == 200
    assert client.get("/thanks").status_code == 200
    cfg = client.get("/api/config")
    assert cfg.status_code == 200
    assert "gpt-4o" in cfg.json()["pricing_usd_per_1m"]


def test_history_pagination_and_search(monkeypatch):
    _rate_buckets.clear()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    ids = []
    try:
        for marker in ("alpha_marker_x9", "beta_marker_y7"):
            resp = client.post(
                "/api/optimize",
                json={"prompt": f"Please kindly summarize {marker} in valid JSON format."},
            )
            assert resp.status_code == 200
            ids.append(resp.json()["id"])

        filtered = client.get("/api/history", params={"q": "alpha_marker_x9", "limit": 5})
        assert filtered.status_code == 200
        runs = filtered.json()["runs"]
        assert len(runs) == 1
        assert "alpha_marker_x9" in runs[0]["optimized_prompt"]

        paged = client.get("/api/history", params={"limit": 1, "offset": 0})
        assert paged.status_code == 200
        assert len(paged.json()["runs"]) == 1

        bad = client.get("/api/history", params={"limit": 999})
        assert bad.status_code == 422
    finally:
        for run_id in ids:
            client.delete(f"/api/history/{run_id}")
        _rate_buckets.clear()


def test_get_single_history_run_and_404(monkeypatch):
    _rate_buckets.clear()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    resp = client.post(
        "/api/optimize",
        json={"prompt": "Please kindly return valid JSON with key status."},
    )
    assert resp.status_code == 200
    run_id = resp.json()["id"]
    try:
        detail = client.get(f"/api/history/{run_id}")
        assert detail.status_code == 200
        body = detail.json()
        assert body["id"] == run_id
        assert "original_prompt" in body
        assert "optimized_prompt" in body
        assert "created_at" in body

        missing = client.get("/api/history/99999999")
        assert missing.status_code == 404
    finally:
        client.delete(f"/api/history/{run_id}")
        _rate_buckets.clear()


def test_extra_fields_rejected_and_xff_spoof_blocked(monkeypatch):
    _rate_buckets.clear()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    extra_resp = client.post(
        "/api/optimize",
        json={"prompt": "Please kindly return valid JSON.", "unexpected_field": True},
    )
    assert extra_resp.status_code == 422

    ids = []
    try:
        # Rotating the leftmost X-Forwarded-For IP while the rightmost proxy-appended IP
        # stays constant must still hit the 20-request rate limit.
        for i in range(20):
            r = client.post(
                "/api/optimize",
                headers={"x-forwarded-for": f"10.0.0.{i}, 198.51.100.42"},
                json={"prompt": "Please kindly return valid JSON with key ok."},
            )
            assert r.status_code == 200
            ids.append(r.json()["id"])

        blocked = client.post(
            "/api/optimize",
            headers={"x-forwarded-for": "10.0.0.99, 198.51.100.42"},
            json={"prompt": "Please kindly return valid JSON with key ok."},
        )
        assert blocked.status_code == 429
        assert blocked.headers.get("retry-after") == "60"
    finally:
        for run_id in ids:
            client.delete(f"/api/history/{run_id}")
        _rate_buckets.clear()


def test_security_headers_and_api_no_store():
    home = client.get("/", headers={"x-forwarded-proto": "https"})
    assert home.status_code == 200
    assert home.headers["cross-origin-opener-policy"] == "same-origin"
    assert home.headers["cross-origin-resource-policy"] == "same-origin"
    assert home.headers["x-permitted-cross-domain-policies"] == "none"
    assert "max-age=31536000" in home.headers["strict-transport-security"]

    cfg = client.get("/api/config")
    assert cfg.status_code == 200
    assert cfg.headers["cache-control"] == "no-store"


def test_health_and_history_not_found_and_empty_prompt_validation():
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json().get("status") == "ok"

    missing_get = client.get("/api/history/999999")
    assert missing_get.status_code == 404

    missing_del = client.delete("/api/history/999999")
    assert missing_del.status_code == 404

    bad_req = client.post("/api/optimize", json={"prompt": "   "})
    assert bad_req.status_code == 422
