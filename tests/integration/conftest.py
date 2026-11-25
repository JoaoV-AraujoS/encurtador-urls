import os

import pytest
from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.config import Settings
from app.main import create_app


@pytest.fixture(scope="session")
def database_url():
    load_dotenv(".env.test", override=False)
    value = os.getenv("TEST_DATABASE_URL")
    if not value:
        pytest.fail("Defina TEST_DATABASE_URL ou copie .env.test.example para .env.test.")
    url = make_url(value)
    if url.drivername != "postgresql+psycopg" or not (url.database or "").endswith("_test"):
        pytest.fail("Os testes exigem PostgreSQL e um banco cujo nome termine com _test.")
    return value


@pytest.fixture(scope="session")
def engine(database_url):
    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url
    try:
        command.upgrade(Config("alembic.ini"), "head")
    finally:
        if previous is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous
    engine = create_engine(database_url)
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_database(engine):
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE access_events, short_links RESTART IDENTITY"))


@pytest.fixture
def application(database_url):
    return create_app(
        Settings(database_url=database_url, base_url="http://localhost:8000", _env_file=None)
    )


@pytest.fixture
def client(application):
    with TestClient(application, follow_redirects=False) as client:
        yield client
