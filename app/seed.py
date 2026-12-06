"""Idempotent synthetic fixture for immediate API exploration."""

from sqlalchemy.orm import Session

from app import examples
from app.config import Settings
from app.database import make_session_factory
from app.models import Attachment, Event, Indicator, Participant, Project, Report
from app.reporting import build_report
from app.schemas import EventInput, IndicatorInput, ProjectInput


def seed(session: Session, settings: Settings) -> None:
    if settings.app_env == "production":
        raise RuntimeError("Demo seed is disabled in production")
    for project_id, event_id, indicator_id, grant_id in [
        ("proj_demo", "evt_demo", "ind_demo", "ФПГ-2026-123"),
        ("proj_other", "evt_other", "ind_other", "ФПГ-2026-456"),
    ]:
        if session.get(Project, project_id) is None:
            data = ProjectInput(**{**examples.PROJECT, "fpg_grant_id": grant_id})
            session.add(Project(id=project_id, **data.model_dump()))
        session.flush()
        if session.get(Event, event_id) is None:
            data = EventInput(**examples.EVENT)
            event = Event(
                id=event_id,
                project_id=project_id,
                **data.model_dump(exclude={"participants", "attachments"}),
            )
            event.participants = [Participant(**p.model_dump()) for p in data.participants]
            event.attachments = [
                Attachment(**a.model_dump(exclude={"url"}), url=str(a.url))
                for a in data.attachments
            ]
            session.add(event)
        session.flush()
        if session.get(Indicator, indicator_id) is None:
            data = IndicatorInput(**{**examples.INDICATOR, "event_id": event_id})
            session.add(Indicator(id=indicator_id, project_id=project_id, **data.model_dump()))
    session.flush()
    if session.get(Report, "rep_demo") is None:
        from app.schemas import ReportInput

        data = ReportInput(**examples.REPORT)
        project = session.get(Project, "proj_demo")
        session.add(
            Report(
                id="rep_demo",
                **data.model_dump(),
                status="черновик",
                **build_report(session, project, data.period_start, data.period_end),
            )
        )
    session.commit()


def main() -> None:
    settings = Settings()
    factory = make_session_factory(settings.database_url)
    try:
        with factory() as session:
            seed(session, settings)
        print("Demo ready: proj_demo / evt_demo / ind_demo / rep_demo and a second project.")
    finally:
        factory.kw["bind"].dispose()


if __name__ == "__main__":
    main()
