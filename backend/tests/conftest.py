import os
import sys

# Point at an isolated sqlite file BEFORE importing the app, so tests never
# touch the developer's own controlplane.db.
TEST_DB_PATH = os.path.join(os.path.dirname(__file__), "test_controlplane.db")
if os.path.exists(TEST_DB_PATH):
    os.remove(TEST_DB_PATH)
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["DEMO_MODE"] = "true"

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database.db import SessionLocal
from app.database import bootstrap as bs


@pytest.fixture(scope="session", autouse=True)
def _bootstrap_once():
    db = SessionLocal()
    try:
        bs.bootstrap(db)
    finally:
        db.close()
    yield


@pytest.fixture()
def client():
    return TestClient(app)
