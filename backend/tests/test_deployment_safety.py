# Tests the deployment protections: allowed origins, rate limits on the expensive endpoints, and no secrets in files.
from pathlib import Path

from fastapi.testclient import TestClient

from app import http_limits
from app.ai.limits import RateLimiter
from app.main import app
from fixture_tree import EXPECTED

ROOT = Path(__file__).resolve().parents[2]


def test_allowed_origins_come_from_the_environment(monkeypatch):
    monkeypatch.delenv("FRONTEND_ORIGINS", raising=False)
    assert http_limits.allowed_origins() == ["http://localhost:3000"]
    monkeypatch.setenv("FRONTEND_ORIGINS", "https://foldercity.vercel.app/, http://localhost:3000 ,")
    assert http_limits.allowed_origins() == ["https://foldercity.vercel.app", "http://localhost:3000"]


def test_a_foreign_website_gets_no_cors_permission():
    client = TestClient(app)
    allowed = client.options("/city", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"})
    foreign = client.options("/city", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert "access-control-allow-origin" not in foreign.headers


def test_local_dev_servers_on_any_port_are_allowed():
    client = TestClient(app)
    headers = {"Origin": "http://localhost:3001", "Access-Control-Request-Method": "POST"}
    assert client.options("/city", headers=headers).headers.get("access-control-allow-origin") == "http://localhost:3001"
    tricky = {"Origin": "http://localhost.evil.example", "Access-Control-Request-Method": "POST"}
    assert "access-control-allow-origin" not in client.options("/city", headers=tricky).headers


def test_the_city_endpoint_is_rate_limited(monkeypatch):
    limiter = RateLimiter([(2, 60)])
    monkeypatch.setattr("app.main.city_limiter", lambda: limiter)
    client = TestClient(app)
    codes = [client.post("/city", json=EXPECTED).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert client.post("/city", json=EXPECTED).headers["retry-after"].isdigit()


def test_the_github_import_is_rate_limited_and_public_only(monkeypatch):
    limiter = RateLimiter([(1, 60)])
    monkeypatch.setattr("app.main.import_limiter", lambda: limiter)
    client = TestClient(app)
    first = client.post("/import/github", json={"url": "https://example.com/not/github"})
    second = client.post("/import/github", json={"url": "https://example.com/not/github"})
    assert first.status_code == 400 and "github.com" in first.json()["detail"]
    assert second.status_code == 429


def test_the_deployment_files_hold_no_secrets():
    for name in ("render.yaml", ".env.example", "docker-compose.yml"):
        if not (ROOT / name).exists():
            continue
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "AIza" not in text and "sk-" not in text, name
    assert ".env" in (ROOT / ".gitignore").read_text(encoding="utf-8")


def test_the_rate_limiter_forgets_idle_clients_when_it_grows():
    now = [0.0]
    limiter = RateLimiter([(5, 10)], clock=lambda: now[0])
    for number in range(6000):
        limiter.check(f"client-{number}")
    now[0] = 100.0
    limiter.check("newcomer")
    assert len(limiter._hits) == 1


def test_a_base64_wrapped_scan_is_accepted_like_a_plain_one():
    import base64
    import json

    client = TestClient(app)
    plain = client.post("/city", json=EXPECTED)
    wrapped = client.post("/city", json={"encoded": base64.b64encode(json.dumps(EXPECTED).encode()).decode()})
    assert plain.status_code == wrapped.status_code == 200
    assert wrapped.json() == plain.json()


def test_a_broken_wrapped_scan_gives_422():
    client = TestClient(app)
    assert client.post("/city", json={"encoded": "!!!not base64!!!"}).status_code == 422
    assert client.post("/city", content=b"not json", headers={"Content-Type": "application/json"}).status_code == 422
    assert client.post("/index", json={"rootName": "x"}).status_code == 422
