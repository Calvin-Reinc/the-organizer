from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_spa_root_and_assets_are_served() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Freelance &amp; Project AI Organiser" in response.text

    for asset in ("/static/styles.css", "/static/app.js"):
        asset_response = client.get(asset)
        assert asset_response.status_code == 200


def test_spa_routes_preserve_health_and_api_routes() -> None:
    assert client.get("/health").json() == {"status": "ok"}

    routes = {
        (route.path, method)
        for route in app.routes
        for method in getattr(route, "methods", ())
    }
    assert ("/api/extract", "POST") in routes
    assert ("/api/projects", "GET") in routes
    assert ("/api/tasks", "GET") in routes
