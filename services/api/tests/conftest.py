import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from dukaan_api.config import Settings
from dukaan_api.db import make_engine
from dukaan_api.main import create_app
from dukaan_api.seed import seed
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[3]
API = ROOT / "services" / "api"
TOKEN = "test-token-not-a-real-credential-000000"


@pytest.fixture
def database_url(tmp_path, monkeypatch):
    postgres_url = os.getenv("TEST_DATABASE_URL")
    admin = None
    schema = f"dukaan_test_{uuid4().hex}"
    if postgres_url:
        url = make_url(postgres_url)
        if url.get_backend_name() != "postgresql" or not (url.database or "").endswith("_test"):
            pytest.fail("TEST_DATABASE_URL must use a disposable PostgreSQL database ending _test")
        admin = make_engine(postgres_url)
        with admin.begin() as connection:
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public"))
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        url = url.update_query_dict({"options": f"-csearch_path={schema},public"})
        database_url = url.render_as_string(hide_password=False)
    else:
        database_url = f"sqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("DEV_ADMIN_ENABLED", "false")
    config = Config(str(API / "alembic.ini"))
    try:
        command.upgrade(config, "head")
        seed(database_url, ROOT / "data" / "demo")
        yield database_url
    finally:
        if admin is not None:
            with admin.begin() as connection:
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
            admin.dispose()


@pytest.fixture
def client(database_url):
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        dev_admin_enabled=True,
        dev_admin_token=TOKEN,
    )
    with TestClient(create_app(settings)) as client:
        client.headers["Authorization"] = f"Bearer {TOKEN}"
        yield client
