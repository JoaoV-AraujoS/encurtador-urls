from pydantic import HttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: SecretStr
    base_url: HttpUrl = HttpUrl("http://localhost:8000")

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        try:
            parsed = make_url(value.get_secret_value())
        except Exception:
            raise ValueError("DATABASE_URL deve ser uma conexão PostgreSQL válida.") from None
        if parsed.drivername != "postgresql+psycopg":
            raise ValueError("Use o driver postgresql+psycopg em DATABASE_URL.")
        return value

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: HttpUrl) -> HttpUrl:
        if value.username or value.password or value.query or value.fragment:
            raise ValueError("BASE_URL não pode conter credenciais, query ou fragmento.")
        if value.path not in (None, "/"):
            raise ValueError("BASE_URL deve ser a origem do serviço, sem caminho.")
        return value

    @property
    def public_origin(self) -> str:
        return str(self.base_url).rstrip("/")
