def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "ok"
    assert body["checks"]["db"] == "ok"
    assert body["checks"]["worker"] == "running"
    assert "X-Request-ID" in r.headers


def test_metrics_exposed(client):
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "die_requests_total" in r.text


def test_error_envelope_on_unknown_route(client):
    r = client.get("/v1/documents/does-not-exist")
    assert r.status_code == 404
    body = r.json()
    assert "error" in body or "detail" in body


def test_deep_health_degrades_when_llm_unreachable(client):
    r = client.get("/health", params={"deep": "true"})
    assert r.status_code == 503
    assert r.json()["status"] == "degraded" and r.json()["checks"]["llm"].startswith("error")
