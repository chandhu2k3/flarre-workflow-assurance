import os

# Configure the test environment before importing application modules.
TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://flarre:flarre@127.0.0.1:5433/flarre_assurance_test"
)
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["TEST_DATABASE_URL"] = TEST_DB_URL
os.environ["DEMO_API_TOKEN"] = "flarre-demo-2026"
os.environ["SEMANTIC_EVALUATOR_MODE"] = "heuristic"
os.environ["LLM_API_KEY"] = ""
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["APP_ENV"] = "test"

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import SessionLocal, engine
from app.main import app
from app.models import Base
from app.seed import seed_database

AUTH = {"X-Demo-Token": "flarre-demo-2026"}


@pytest.fixture(scope="session", autouse=True)
def schema():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(autouse=True)
def clean_db():
    with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())
    with SessionLocal() as db:
        seed_database(db, get_settings())
    yield


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture()
def auth_headers():
    return dict(AUTH)
