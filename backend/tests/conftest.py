from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.config import Settings
from app.main import create_app
from app.seed import seed

ORIGIN = "http://localhost:8123"
PASSWORD = "temporary-demo-password"


class TestConfig(BaseSettings):
    __test__ = False
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    test_database_url: str
    database_url: str


@pytest.fixture
def db():
    settings = TestConfig()
    url = make_url(settings.test_database_url)
    if not url.database or url.database == make_url(settings.database_url).database:
        pytest.fail("Choose a separate TEST_DATABASE_URL database")
    schema = "test_" + uuid4().hex
    admin = create_engine(url)
    with admin.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {schema}"))
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    try:
        with engine.begin() as conn:
            config = Config("alembic.ini")
            config.attributes["connection"] = conn
            command.upgrade(config, "head")
        seed(engine, PASSWORD)
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        admin.dispose()


@pytest.fixture
def settings(db):
    return Settings(
        database_url=db.url.render_as_string(hide_password=False),
        _env_file=None,
        jwt_secret=uuid4().hex,
        google_client_id="",
        otp_secret=uuid4().hex,
        mail_mode="disabled",
        app_origin=ORIGIN,
    )


@pytest.fixture
def app(db, settings):
    return create_app(settings, db)


def client(app):
    return TestClient(app, base_url=ORIGIN + "/api/v1/", headers={"Origin": ORIGIN})


@pytest.fixture
def browser(app):
    with client(app) as session:
        yield session


def login(session, name):
    res = session.post("auth/login", json={"email": name + "@example.org", "password": PASSWORD})
    assert res.status_code == 200, res.text
    return res


@pytest.fixture
def asha(browser):
    login(browser, "asha")
    return browser


@pytest.fixture
def kabir(app):
    with client(app) as session:
        login(session, "kabir")
        yield session
