import secrets
import string
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from user_agents import parse

from app.errors import CodeGenerationExhausted, LinkInactive, LinkNotFound
from app.models import AccessEvent, ShortLink
from app.schemas import BrowserAccesses, DailyAccesses, LinkRead, LinkStats

TIMEZONE = "America/Fortaleza"
LOCAL_ZONE = ZoneInfo(TIMEZONE)
CODE_LENGTH = 8
MAX_CODE_ATTEMPTS = 5


def generate_code() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(CODE_LENGTH))


def browser_family(user_agent: str | None) -> str:
    if not user_agent:
        return "Desconhecido"
    family = parse(user_agent[:512]).browser.family.lower()
    for needle, label in [
        ("edge", "Edge"),
        ("opera", "Opera"),
        ("chrome", "Chrome"),
        ("chromium", "Chrome"),
        ("firefox", "Firefox"),
        ("safari", "Safari"),
    ]:
        if needle in family:
            return label
    return "Outro"


def create_link(session: Session, original_url: str) -> ShortLink:
    for _ in range(MAX_CODE_ATTEMPTS):
        link = ShortLink(code=generate_code(), original_url=original_url)
        session.add(link)
        try:
            session.commit()
            return link
        except IntegrityError as error:
            session.rollback()
            # Não tratar qualquer erro de integridade como colisão.
            constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if (
                getattr(error.orig, "sqlstate", None) != "23505"
                or constraint != "uq_short_links_code"
            ):
                raise
    raise CodeGenerationExhausted


def find_link(session: Session, code: str, *, lock: bool = False) -> ShortLink:
    statement = select(ShortLink).where(ShortLink.code == code)
    if lock:
        statement = statement.with_for_update()
    link = session.scalar(statement)
    if link is None:
        raise LinkNotFound
    return link


def access_count(session: Session, link_id: int) -> int:
    return (
        session.scalar(
            select(func.count()).select_from(AccessEvent).where(AccessEvent.link_id == link_id)
        )
        or 0
    )


def serialize_link(link: ShortLink, origin: str, total: int = 0) -> LinkRead:
    return LinkRead(
        code=link.code,
        original_url=link.original_url,
        short_url=f"{origin}/r/{link.code}",
        active=link.active,
        created_at=link.created_at,
        total_accesses=total,
    )


def record_access(session: Session, code: str, user_agent: str | None) -> str:
    # Lock compartilhado permite acessos concorrentes e serializa com a desativação.
    link = session.scalar(
        select(ShortLink).where(ShortLink.code == code).with_for_update(read=True)
    )
    if link is None:
        raise LinkNotFound
    if not link.active:
        raise LinkInactive
    destination = link.original_url
    session.add(AccessEvent(link_id=link.id, browser=browser_family(user_agent)))
    # A confirmação ocorre ANTES de enviar o redirecionamento.
    session.commit()
    return destination


def link_statistics(session: Session, link: ShortLink, start: date, end: date) -> LinkStats:
    start_utc = datetime.combine(start, time.min, LOCAL_ZONE).astimezone(UTC)
    end_utc = datetime.combine(end + timedelta(days=1), time.min, LOCAL_ZONE).astimezone(UTC)
    local_day = func.date(func.timezone(TIMEZONE, AccessEvent.accessed_at))
    # Uma única consulta mantém total, dias e navegadores no mesmo snapshot.
    rows = session.execute(
        select(local_day.label("day"), AccessEvent.browser, func.count().label("accesses"))
        .where(
            AccessEvent.link_id == link.id,
            AccessEvent.accessed_at >= start_utc,
            AccessEvent.accessed_at < end_utc,
        )
        .group_by(local_day, AccessEvent.browser)
    ).all()
    daily: Counter = Counter()
    browsers: Counter = Counter()
    for row in rows:
        daily[row.day] += row.accesses
        browsers[row.browser] += row.accesses
    return LinkStats(
        code=link.code,
        timezone=TIMEZONE,
        start_date=start,
        end_date=end,
        total_accesses=sum(daily.values()),
        daily=[
            DailyAccesses(date=day, accesses=daily[day])
            for day in (start + timedelta(days=i) for i in range((end - start).days + 1))
        ],
        browsers=[
            BrowserAccesses(browser=name, accesses=count)
            for name, count in sorted(browsers.items(), key=lambda item: (-item[1], item[0]))
        ],
    )
