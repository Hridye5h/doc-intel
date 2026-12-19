"""The web page at / and the optional access code (X-API-Key) used by deployments."""

from fastapi.testclient import TestClient


def test_web_page_is_served(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert "Multimodal Document Intelligence Engine" in r.text
    assert "X-API-Key" in r.text  # the page sends the access code to the API


def test_access_code_guards_the_api_but_not_the_page(client, monkeypatch):
    import app.main as main

    guarded = main.get_settings().model_copy(update={"api_key": "test-access-code"})
    monkeypatch.setattr(main, "get_settings", lambda: guarded)
    app = main.create_app()
    c = TestClient(app)  # no lifespan needed: the session client already initialised the database

    assert c.get("/").status_code == 200
    assert c.get("/health").status_code in (200, 503)

    r = c.get("/v1/documents")
    assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHORIZED"
    assert c.get("/v1/documents", headers={"X-API-Key": "wrong"}).status_code == 401

    ok = c.get("/v1/documents/does-not-exist", headers={"X-API-Key": "test-access-code"})
    assert ok.status_code == 404  # past the guard, into the route
