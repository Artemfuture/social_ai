import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


@pytest.fixture
def settings():
    from app.config import Settings

    return Settings(_env_file=None, database_url="sqlite+pysqlite:///:memory:", app_env="test")


@pytest.fixture
def db_engine():
    from app.models import Base

    url = os.getenv("TEST_DATABASE_URL")
    if url:
        engine = create_engine(url)
    else:
        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_factory(db_engine):
    with db_engine.connect() as connection:
        transaction = connection.begin()
        yield sessionmaker(bind=connection, join_transaction_mode="create_savepoint")
        transaction.rollback()


@pytest.fixture
def client(settings, db_factory):
    from app.database import get_db
    from app.main import create_app

    app = create_app(settings)

    def override_db():
        with db_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as c:
        yield c


@pytest.fixture
def project_data():
    return {
        "name": "Помощь рядом",
        "fpg_grant_id": "ФПГ-2026-123",
        "start_date": "2026-01-01",
        "end_date": "2026-12-31",
        "org_size": 5,
        "description": "Социальные консультации",
    }


@pytest.fixture
def event_data():
    return {
        "title": "Консультации",
        "date": "2026-02-15",
        "location": "Центр помощи",
        "description": "Проведены консультации",
        "participants": [{"pseudonym": "P-a1b2c3d4", "category": "благополучатель"}],
        "attachments": [
            {
                "file_name": "report.pdf",
                "material_type": "документ",
                "url": "https://example.com/report.pdf",
            }
        ],
    }


@pytest.fixture
def project(client, project_data):
    response = client.post("/api/v1/projects", json=project_data)
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def event(client, project, event_data):
    response = client.post(f"/api/v1/projects/{project['id']}/events", json=event_data)
    assert response.status_code == 201
    return response.json()
