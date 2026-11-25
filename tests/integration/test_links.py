import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import services
from app.database import get_session
from app.main import create_app
from app.models import AccessEvent, ShortLink

CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)


def new_link(client, url="https://example.com/material?turma=1#inicio"):
    response = client.post("/api/v1/links", json={"original_url": url})
    assert response.status_code == 201
    return response.json()


def test_create_redirect_and_count(client):
    link = new_link(client)
    assert len(link["code"]) == 8
    assert link["short_url"] == f"http://localhost:8000/r/{link['code']}"
    assert link["total_accesses"] == 0
    response = client.get(f"/r/{link['code']}", headers={"User-Agent": CHROME})
    assert response.status_code == 302
    assert response.headers["location"] == link["original_url"]
    assert response.headers["cache-control"] == "no-store"
    assert client.get(f"/api/v1/links/{link['code']}").json()["total_accesses"] == 1


@pytest.mark.parametrize(
    "url",
    [
        "nao-e-url",
        "ftp://example.com/file",
        "javascript:alert(1)",
        "file:///etc/passwd",
        "https://user:password@example.com",
        "https://example.com/\r\nLocation:bad",
        "https://example.com/" + "a" * 4096,
    ],
)
def test_invalid_destinations(client, url):
    assert client.post("/api/v1/links", json={"original_url": url}).status_code == 422


def test_extra_fields_and_missing_destination(client):
    assert client.post("/api/v1/links", json={}).status_code == 422
    assert (
        client.post(
            "/api/v1/links", json={"original_url": "https://example.com", "code": "custom"}
        ).status_code
        == 422
    )


def test_missing_links_do_not_record_events(client, engine):
    assert client.get("/r/unknown1").status_code == 404
    assert client.get("/api/v1/links/unknown1/stats").status_code == 404
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(AccessEvent)) == 0


def test_deactivation_is_idempotent_and_preserves_history(client):
    link = new_link(client)
    path = f"/api/v1/links/{link['code']}"
    client.get(f"/r/{link['code']}")
    assert client.post(f"{path}/deactivate").json()["active"] is False
    assert client.post(f"{path}/deactivate").status_code == 200
    assert client.get(f"/r/{link['code']}").status_code == 410
    assert client.get(path).json()["total_accesses"] == 1


def test_listing_pagination_and_filter(client):
    first, second = new_link(client), new_link(client)
    client.post(f"/api/v1/links/{first['code']}/deactivate")
    response = client.get("/api/v1/links?limit=1&offset=0").json()
    assert response["total"] == 2
    assert response["items"][0]["code"] == second["code"]
    assert client.get("/api/v1/links?active=false").json()["items"][0]["code"] == first["code"]
    assert client.get("/api/v1/links?limit=101").status_code == 422
    assert client.get("/api/v1/links?offset=-1").status_code == 422


def test_collision_retries_without_overwriting(client, monkeypatch):
    monkeypatch.setattr(services, "generate_code", lambda: "same0001")
    first = new_link(client, "https://example.com/first")
    codes = iter(["same0001", "next0002"])
    monkeypatch.setattr(services, "generate_code", lambda: next(codes))
    second = new_link(client, "https://example.com/second")
    assert second["code"] == "next0002"
    assert client.get(f"/r/{first['code']}").headers["location"] == "https://example.com/first"


def test_collision_exhaustion_returns_503(client, monkeypatch):
    monkeypatch.setattr(services, "generate_code", lambda: "same0001")
    new_link(client)
    response = client.post("/api/v1/links", json={"original_url": "https://example.com/other"})
    assert response.status_code == 503
    assert client.get("/api/v1/links").json()["total"] == 1


def test_date_boundaries_zero_days_and_browser_totals(client, engine):
    link = new_link(client)
    with Session(engine) as session:
        link_id = session.scalar(select(ShortLink.id).where(ShortLink.code == link["code"]))
        for instant, browser in [
            (datetime(2026, 11, 20, 2, 59, 59, tzinfo=UTC), "Chrome"),  # dia 19 local
            (datetime(2026, 11, 20, 3, 0, 0, tzinfo=UTC), "Firefox"),  # dia 20 local
            (datetime(2026, 11, 21, 3, 0, 0, tzinfo=UTC), "Safari"),  # fora do filtro
        ]:
            session.add(AccessEvent(link_id=link_id, accessed_at=instant, browser=browser))
        session.commit()
    stats = client.get(
        f"/api/v1/links/{link['code']}/stats?start_date=2026-11-18&end_date=2026-11-20"
    ).json()
    assert stats["timezone"] == "America/Fortaleza"
    assert stats["total_accesses"] == 2
    assert stats["daily"] == [
        {"date": "2026-11-18", "accesses": 0},
        {"date": "2026-11-19", "accesses": 1},
        {"date": "2026-11-20", "accesses": 1},
    ]
    assert sum(row["accesses"] for row in stats["browsers"]) == 2
    assert client.get(f"/api/v1/links/{link['code']}").json()["total_accesses"] == 3


@pytest.mark.parametrize(
    "query",
    [
        "start_date=2026-11-21&end_date=2026-11-20",
        "start_date=2020-01-01&end_date=2026-11-20",
        "start_date=invalid",
        "end_date=9999-12-31",
    ],
)
def test_invalid_stats_period(client, query):
    link = new_link(client)
    assert client.get(f"/api/v1/links/{link['code']}/stats?{query}").status_code == 422


def test_no_events_returns_zero_and_default_30_days(client):
    link = new_link(client)
    stats = client.get(f"/api/v1/links/{link['code']}/stats").json()
    assert stats["total_accesses"] == 0
    assert len(stats["daily"]) == 30
    assert stats["browsers"] == []


def test_database_write_failure_never_redirects(client, application):
    link = new_link(client)

    def broken_session():
        with application.state.session_factory() as session:

            def fail_commit():
                raise OperationalError("test failure", {}, Exception("sensitive-value"))

            session.commit = fail_commit
            yield session

    application.dependency_overrides[get_session] = broken_session
    response = client.get(f"/r/{link['code']}")
    assert response.status_code == 503
    assert "location" not in response.headers
    assert "sensitive-value" not in response.text
    application.dependency_overrides.clear()
    assert client.get(f"/api/v1/links/{link['code']}").json()["total_accesses"] == 0


def test_data_survives_application_restart(client, application):
    link = new_link(client)
    client.get(f"/r/{link['code']}")
    second_app = create_app(application.state.settings)
    with TestClient(second_app) as second_client:
        saved = second_client.get(f"/api/v1/links/{link['code']}")
        assert saved.status_code == 200
        assert saved.json()["total_accesses"] == 1


def test_concurrent_accesses_are_not_lost(client, application):
    link = new_link(client)

    def visit(_):
        return client.get(f"/r/{link['code']}").status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(visit, range(12)))
    assert statuses == [302] * 12
    assert client.get(f"/api/v1/links/{link['code']}").json()["total_accesses"] == 12


def test_health_and_openapi(client):
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").json() == {"status": "ready"}
    assert client.get("/docs").status_code == 200
    assert "/api/v1/links" in client.get("/openapi.json").json()["paths"]


def test_logs_use_normalized_routes_and_omit_destinations(client, caplog):
    link = new_link(client, "https://example.com/private?token=do-not-log-this")
    client.get(f"/r/{link['code']}?token=also-not-logged")
    records = [record for record in caplog.records if record.getMessage() == "http_request"]
    assert records[-1].route == "/r/{code}"
    assert records[-1].status == 302
    assert records[-1].duration_ms >= 0
    assert "do-not-log-this" not in caplog.text
    assert "also-not-logged" not in caplog.text
    from app.logging_config import JSONFormatter

    assert json.loads(JSONFormatter().format(records[-1]))["route"] == "/r/{code}"
