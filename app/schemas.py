from datetime import date, datetime
from typing import Annotated

from pydantic import AnyUrl, BaseModel, ConfigDict, UrlConstraints, field_validator

DestinationURL = Annotated[
    AnyUrl,
    UrlConstraints(allowed_schemes=["http", "https"], host_required=True, max_length=4096),
]


class LinkCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    original_url: DestinationURL

    @field_validator("original_url", mode="before")
    @classmethod
    def reject_control_characters(cls, value):
        if isinstance(value, str) and any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
            raise ValueError("A URL não pode conter caracteres de controle.")
        return value

    @field_validator("original_url")
    @classmethod
    def reject_credentials(cls, value: AnyUrl) -> AnyUrl:
        if value.username or value.password:
            raise ValueError("A URL não pode conter usuário ou senha.")
        return value


class LinkRead(BaseModel):
    code: str
    original_url: str
    short_url: str
    active: bool
    created_at: datetime
    total_accesses: int


class LinkPage(BaseModel):
    items: list[LinkRead]
    total: int
    limit: int
    offset: int


class DailyAccesses(BaseModel):
    date: date
    accesses: int


class BrowserAccesses(BaseModel):
    browser: str
    accesses: int


class LinkStats(BaseModel):
    code: str
    timezone: str
    start_date: date
    end_date: date
    total_accesses: int
    daily: list[DailyAccesses]
    browsers: list[BrowserAccesses]
