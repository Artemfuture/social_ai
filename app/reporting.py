"""Database reads and mapping to the calculation module; no HTTP dependencies."""

from dataclasses import asdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.domain.calculations import EventData, IndicatorData, ProjectData, calculate_report
from app.models import Event, Indicator, Project


def build_report(session: Session, project: Project, start: date, end: date) -> dict:
    events = session.scalars(
        select(Event)
        .where(Event.project_id == project.id, Event.date >= start, Event.date <= end)
        .options(selectinload(Event.participants), selectinload(Event.attachments))
        .order_by(Event.date, Event.id)
    ).all()
    indicators = session.scalars(
        select(Indicator)
        .join(Event, (Event.id == Indicator.event_id) & (Event.project_id == Indicator.project_id))
        .where(Indicator.project_id == project.id, Event.date >= start, Event.date <= end)
        .order_by(Indicator.id)
    ).all()
    project_data = ProjectData(
        project.id, project.name, project.fpg_grant_id, project.start_date, project.end_date
    )
    event_data = [
        EventData(
            e.id,
            e.project_id,
            e.title,
            e.date,
            e.description,
            len(e.participants),
            len(e.attachments),
        )
        for e in events
    ]
    indicator_data = [
        IndicatorData(
            i.id,
            i.project_id,
            i.name,
            i.indicator_type,
            i.value,
            i.unit,
            i.event_id,
            i.target_value,
        )
        for i in indicators
    ]
    result = calculate_report(project_data, event_data, indicator_data)
    # Snapshot contains only report inputs, never real participant names or credentials.
    result["snapshot"] = {
        "project": {
            **asdict(project_data),
            "start_date": str(project_data.start_date),
            "end_date": str(project_data.end_date),
        },
        "events": [{**asdict(e), "date": str(e.date)} for e in event_data],
        "indicators": [
            {
                **asdict(i),
                "value": str(i.value),
                "target_value": str(i.target_value) if i.target_value is not None else None,
            }
            for i in indicator_data
        ],
    }
    return result
