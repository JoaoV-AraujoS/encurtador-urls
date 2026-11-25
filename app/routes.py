import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_session
from app.models import AccessEvent, ShortLink
from app.schemas import LinkCreate, LinkPage, LinkRead, LinkStats
from app.services import (
    LOCAL_ZONE,
    access_count,
    create_link,
    find_link,
    link_statistics,
    record_access,
    serialize_link,
)

logger = logging.getLogger("shortener")
SessionDependency = Annotated[Session, Depends(get_session)]
links = APIRouter(prefix="/api/v1/links", tags=["Links locais"])
public = APIRouter(tags=["Redirecionamento"])
health = APIRouter(prefix="/health", tags=["Saúde"])


@links.post("", response_model=LinkRead, status_code=201)
def post_link(payload: LinkCreate, request: Request, session: SessionDependency):
    link = create_link(session, str(payload.original_url))
    logger.info("link_created")
    return serialize_link(link, request.app.state.settings.public_origin)


@links.get("", response_model=LinkPage)
def list_links(
    request: Request,
    session: SessionDependency,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
    active: bool | None = None,
):
    condition = [] if active is None else [ShortLink.active == active]
    count = session.scalar(select(func.count()).select_from(ShortLink).where(*condition)) or 0
    counts = (
        select(AccessEvent.link_id, func.count().label("total"))
        .group_by(AccessEvent.link_id)
        .subquery()
    )
    rows = session.execute(
        select(ShortLink, func.coalesce(counts.c.total, 0))
        .outerjoin(counts, ShortLink.id == counts.c.link_id)
        .where(*condition)
        .order_by(ShortLink.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return LinkPage(
        items=[
            serialize_link(link, request.app.state.settings.public_origin, total)
            for link, total in rows
        ],
        total=count,
        limit=limit,
        offset=offset,
    )


@links.get("/{code}", response_model=LinkRead)
def get_link(code: str, request: Request, session: SessionDependency):
    link = find_link(session, code)
    return serialize_link(
        link, request.app.state.settings.public_origin, access_count(session, link.id)
    )


@links.post("/{code}/deactivate", response_model=LinkRead)
def deactivate_link(code: str, request: Request, session: SessionDependency):
    link = find_link(session, code, lock=True)
    link.active = False
    session.commit()
    logger.info("link_deactivated")
    return serialize_link(
        link, request.app.state.settings.public_origin, access_count(session, link.id)
    )


@links.get("/{code}/stats", response_model=LinkStats)
def get_statistics(
    code: str,
    session: SessionDependency,
    start_date: date | None = None,
    end_date: date | None = None,
):
    today = datetime.now(LOCAL_ZONE).date()
    end = end_date or today
    minimum, maximum = date(1970, 1, 1), date(9998, 12, 31)
    if not minimum <= end <= maximum:
        raise HTTPException(422, "As datas devem estar entre 1970-01-01 e 9998-12-31.")
    start = start_date or max(minimum, end - timedelta(days=29))
    if start < minimum or start > end or (end - start).days > 365:
        raise HTTPException(422, "Use um período de 1 a 366 dias, com início anterior ao fim.")
    return link_statistics(session, find_link(session, code), start, end)


@public.get("/r/{code}", response_class=RedirectResponse, status_code=302)
def redirect_link(code: str, request: Request, session: SessionDependency):
    destination = record_access(session, code, request.headers.get("user-agent"))
    return RedirectResponse(destination, status_code=302, headers={"Cache-Control": "no-store"})


@health.get("/live")
def liveness():
    return {"status": "ok"}


@health.get("/ready")
def readiness(session: SessionDependency):
    # Confere conectividade e a presença das tabelas da migração inicial.
    session.execute(select(ShortLink.id).limit(1))
    session.execute(select(AccessEvent.id).limit(1))
    return {"status": "ready"}


@public.get("/", include_in_schema=False)
def root(request: Request):
    accept = request.headers.get("accept", "")
    index_file = Path(__file__).resolve().parent / "static" / "index.html"
    if index_file.is_file() and ("text/html" in accept or "*/*" in accept or not accept):
        return FileResponse(index_file)
    return Response(
        content='{"service":"encurtador-urls","stage":"local-sem-autenticacao","docs":"/docs"}',
        media_type="application/json",
    )
