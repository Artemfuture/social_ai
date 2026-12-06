import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete


@pytest.mark.postgres
@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="requires dedicated PostgreSQL DB")
def test_concurrent_submit_has_one_success_and_one_conflict(settings):
    from app import examples
    from app.database import make_session_factory
    from app.main import create_app
    from app.models import Attachment, Event, Indicator, Participant, Project, Report
    from app.schemas import EventInput, IndicatorInput, ProjectInput

    settings.database_url = os.environ["TEST_DATABASE_URL"]
    factory = make_session_factory(settings.database_url)
    suffix = uuid4().hex
    project_id, event_id = "p_" + suffix, "e_" + suffix
    try:
        with factory() as session:
            session.add(Project(id=project_id, **ProjectInput(**examples.PROJECT).model_dump()))
            session.flush()
            payload = EventInput(**examples.EVENT)
            event = Event(
                id=event_id,
                project_id=project_id,
                **payload.model_dump(exclude={"participants", "attachments"}),
            )
            event.participants = [Participant(**p.model_dump()) for p in payload.participants]
            event.attachments = [
                Attachment(**a.model_dump(exclude={"url"}), url=str(a.url))
                for a in payload.attachments
            ]
            session.add(event)
            session.flush()
            payload = IndicatorInput(**{**examples.INDICATOR, "event_id": event_id})
            session.add(Indicator(project_id=project_id, **payload.model_dump()))
            session.commit()
        app = create_app(settings)
        with TestClient(app) as client:
            report = client.post(
                "/api/v1/reports", json={**examples.REPORT, "project_id": project_id}
            ).json()
            barrier = Barrier(2)

            def submit(_):
                barrier.wait(timeout=10)
                return client.post(f"/api/v1/reports/{report['id']}/submit").status_code

            with ThreadPoolExecutor(max_workers=2) as executor:
                codes = list(executor.map(submit, range(2)))
            assert sorted(codes) == [200, 409]
    finally:
        with factory() as session:
            session.execute(delete(Report).where(Report.project_id == project_id))
            session.execute(delete(Indicator).where(Indicator.project_id == project_id))
            for event in session.scalars(select_event(event_id)):
                session.delete(event)
            session.flush()
            session.execute(delete(Project).where(Project.id == project_id))
            session.commit()
        factory.kw["bind"].dispose()


def select_event(event_id):
    from sqlalchemy import select

    from app.models import Event

    return select(Event).where(Event.id == event_id)
