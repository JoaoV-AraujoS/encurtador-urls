import pytest
from pydantic import ValidationError

from app.config import Settings
from app.services import browser_family


def test_config_rejects_other_databases():
    with pytest.raises(ValidationError):
        Settings(database_url="sqlite:///local.db", _env_file=None)


@pytest.mark.parametrize(
    "origin", ["https://example.com/path", "https://u:p@example.com", "https://example.com?q=1"]
)
def test_public_origin_has_no_path_or_credentials(origin):
    with pytest.raises(ValidationError):
        Settings(
            database_url="postgresql+psycopg://localhost/shortener_test",
            base_url=origin,
            _env_file=None,
        )


def test_unknown_browser():
    assert browser_family(None) == "Desconhecido"
    assert browser_family("unrecognized-agent") == "Outro"
