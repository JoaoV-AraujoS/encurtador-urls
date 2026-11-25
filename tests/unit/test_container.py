from unittest.mock import Mock

from sqlalchemy.engine import make_url

from app import container_entrypoint


def test_container_escapes_password_and_preserves_command(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    for key, value in {
        "POSTGRES_USER": "local-user",
        "POSTGRES_PASSWORD": "demo:p@ss/word%",
        "POSTGRES_DB": "shortener",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr("sys.argv", ["entrypoint", "alembic", "upgrade", "head"])
    execute = Mock()
    monkeypatch.setattr(container_entrypoint.os, "execvp", execute)
    container_entrypoint.main()
    parsed = make_url(container_entrypoint.os.environ["DATABASE_URL"])
    assert parsed.password == "demo:p@ss/word%"
    assert parsed.host == "db"
    execute.assert_called_once_with("alembic", ["alembic", "upgrade", "head"])
