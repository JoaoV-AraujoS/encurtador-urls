from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app import services
from app.errors import CodeGenerationExhausted, LinkInactive, LinkNotFound
from app.routes import get_statistics, redirect_link
from app.schemas import LinkCreate


@pytest.mark.parametrize(
    "value",
    [
        "not-a-url",
        "ftp://example.com",
        "javascript:alert(1)",
        "file:///etc/passwd",
        "https://user:password@example.com",
        "https://example.com/\r\nheader:value",
        "https://example.com/" + "a" * 4096,
    ],
)
def test_reject_unsafe_or_invalid_url(value):
    with pytest.raises(ValidationError):
        LinkCreate(original_url=value)


@pytest.mark.parametrize("value", ["https://example.com/p?q=1#part", "http://localhost:9000/path"])
def test_keep_destination_query_and_fragment(value):
    assert str(LinkCreate(original_url=value).original_url) == value


def test_creation_payload_does_not_accept_custom_code():
    with pytest.raises(ValidationError):
        LinkCreate(original_url="https://example.com", code="custom")


def collision_error(constraint="uq_short_links_code"):
    original = SimpleNamespace(sqlstate="23505", diag=SimpleNamespace(constraint_name=constraint))
    return IntegrityError("insert", {}, original)


def test_retry_only_the_short_code_unique_constraint(monkeypatch):
    session = Mock(spec=Session)
    session.commit.side_effect = [collision_error(), None]
    monkeypatch.setattr(services, "generate_code", Mock(side_effect=["first001", "second02"]))
    result = services.create_link(session, "https://example.com")
    assert result.code == "second02"
    assert session.commit.call_count == 2
    session.rollback.assert_called_once()


def test_other_integrity_errors_are_not_hidden():
    session = Mock(spec=Session)
    session.commit.side_effect = collision_error("another_constraint")
    with pytest.raises(IntegrityError):
        services.create_link(session, "https://example.com")
    session.rollback.assert_called_once()


def test_exhaustion_has_a_finite_limit():
    session = Mock(spec=Session)
    session.commit.side_effect = collision_error()
    with pytest.raises(CodeGenerationExhausted):
        services.create_link(session, "https://example.com")
    assert session.commit.call_count == services.MAX_CODE_ATTEMPTS


def test_event_is_confirmed_before_redirect_is_created():
    session = Mock(spec=Session)
    session.scalar.return_value = SimpleNamespace(
        id=42, active=True, original_url="https://example.com/"
    )
    request = SimpleNamespace(headers={})
    response = redirect_link("test0001", request, session)
    session.commit.assert_called_once()
    event = session.add.call_args.args[0]
    assert event.link_id == 42
    assert event.browser == "Desconhecido"
    assert response.status_code == 302
    assert response.headers["location"] == "https://example.com/"
    assert response.headers["cache-control"] == "no-store"


def test_no_redirect_response_when_commit_fails():
    session = Mock(spec=Session)
    session.scalar.return_value = SimpleNamespace(
        id=42, active=True, original_url="https://example.com/"
    )
    session.commit.side_effect = OperationalError("insert", {}, Exception("db unavailable"))
    with pytest.raises(OperationalError):
        redirect_link("test0001", SimpleNamespace(headers={}), session)


@pytest.mark.parametrize(
    "link,error",
    [
        (None, LinkNotFound),
        (SimpleNamespace(id=42, active=False), LinkInactive),
    ],
)
def test_missing_or_inactive_link_does_not_create_an_event(link, error):
    session = Mock(spec=Session)
    session.scalar.return_value = link
    with pytest.raises(error):
        services.record_access(session, "test0001", None)
    session.add.assert_not_called()
    session.commit.assert_not_called()


def test_aggregate_rows_keep_total_days_and_browsers_consistent():
    session = Mock(spec=Session)
    session.execute.return_value.all.return_value = [
        SimpleNamespace(day=date(2026, 11, 19), browser="Chrome", accesses=2),
        SimpleNamespace(day=date(2026, 11, 19), browser="Firefox", accesses=1),
        SimpleNamespace(day=date(2026, 11, 20), browser="Chrome", accesses=1),
    ]
    result = services.link_statistics(
        session, SimpleNamespace(id=42, code="test0001"), date(2026, 11, 18), date(2026, 11, 20)
    )
    assert [day.accesses for day in result.daily] == [0, 3, 1]
    assert result.total_accesses == 4
    assert {row.browser: row.accesses for row in result.browsers} == {"Chrome": 3, "Firefox": 1}


@pytest.mark.parametrize(
    "start,end",
    [
        (date(2026, 11, 21), date(2026, 11, 20)),
        (date(2020, 1, 1), date(2026, 11, 20)),
        (None, date.max),
        (None, date.min),
        (date.min, date(2026, 11, 20)),
    ],
)
def test_invalid_periods_fail_before_query(start, end):
    session = Mock(spec=Session)
    with pytest.raises(HTTPException) as error:
        get_statistics("test0001", session, start_date=start, end_date=end)
    assert error.value.status_code == 422
    session.execute.assert_not_called()
    session.scalar.assert_not_called()


def test_serialized_link_uses_configured_origin():
    link = SimpleNamespace(
        code="test0001",
        original_url="https://example.com/",
        active=True,
        created_at=datetime(2026, 11, 21, tzinfo=UTC),
    )
    result = services.serialize_link(link, "https://short.example.com", total=3)
    assert result.short_url == "https://short.example.com/r/test0001"
    assert result.total_accesses == 3
