import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_db
from app.db import SessionLocal
from app.main import app


@pytest.fixture
def client():
    original_overrides = app.dependency_overrides.copy()

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)