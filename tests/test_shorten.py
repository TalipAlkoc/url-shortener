import pytest

pytestmark = pytest.mark.asyncio


async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


async def test_shorten_creates_short_url(client):
    resp = await client.post("/shorten", json={"url": "https://example.com/some/path"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["target_url"] == "https://example.com/some/path"
    assert len(body["code"]) == 7
    assert body["code"] in body["short_url"]


async def test_redirect_follows_to_target(client):
    shorten_resp = await client.post("/shorten", json={"url": "https://example.com"})
    code = shorten_resp.json()["code"]

    resp = await client.get(f"/{code}", follow_redirects=False)
    assert resp.status_code == 307
    assert resp.headers["location"] == "https://example.com/"


async def test_unknown_code_returns_404(client):
    resp = await client.get("/doesnotexist")
    assert resp.status_code == 404


async def test_stats_reflects_click_count(client):
    shorten_resp = await client.post("/shorten", json={"url": "https://example.com"})
    code = shorten_resp.json()["code"]

    await client.get(f"/{code}", follow_redirects=False)
    await client.get(f"/{code}", follow_redirects=False)

    resp = await client.get(f"/stats/{code}")
    assert resp.status_code == 200
    assert resp.json()["total_clicks"] == 2


async def test_shorten_rejects_invalid_url(client):
    resp = await client.post("/shorten", json={"url": "not-a-url"})
    assert resp.status_code == 422


async def test_rate_limit_blocks_after_threshold(client):
    for _ in range(10):
        resp = await client.post("/shorten", json={"url": "https://example.com"})
        assert resp.status_code == 200

    resp = await client.post("/shorten", json={"url": "https://example.com"})
    assert resp.status_code == 429
