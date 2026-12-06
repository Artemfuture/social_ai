from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from sqlalchemy import select

from app.database import Db
from app.domain.calculations import calculate_deviation
from app.models import Attachment, Event, Indicator, Participant, Project, ProjectHistory
from app.schemas import (
    EventInput,
    EventResponse,
    HistoryResponse,
    IndicatorInput,
    IndicatorResponse,
    ProjectInput,
    ProjectResponse,
)

router = APIRouter(prefix="/projects", tags=["Projects"])
ProjectId = Annotated[str, Path(examples=["proj_demo"])]


def locked_project(session, project_id: str) -> Project:
    project = session.scalar(
        select(Project)
        .where(Project.id == project_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("", response_model=ProjectResponse, status_code=201)
def create_project(payload: ProjectInput, session: Db):
    project = Project(**payload.model_dump())
    session.add(project)
    session.commit()
    session.refresh(project)
    return project


@router.put("/{project_id}", response_model=ProjectResponse)
def update_project(project_id: ProjectId, payload: ProjectInput, session: Db):
    project = locked_project(session, project_id)
    for field, new in payload.model_dump().items():
        old = getattr(project, field)
        if old != new:
            session.add(
                ProjectHistory(
                    project_id=project_id,
                    field_name=field,
                    old_value=old.isoformat() if isinstance(old, date) else old,
                    new_value=new.isoformat() if isinstance(new, date) else new,
                )
            )
            setattr(project, field, new)
    session.commit()
    session.refresh(project)
    return project


@router.get("/{project_id}/history", response_model=list[HistoryResponse])
def project_history(project_id: ProjectId, session: Db):
    if session.get(Project, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return session.scalars(
        select(ProjectHistory)
        .where(ProjectHistory.project_id == project_id)
        .order_by(ProjectHistory.timestamp, ProjectHistory.id)
    ).all()


@router.post("/{project_id}/events", response_model=EventResponse, status_code=201)
def create_event(project_id: ProjectId, payload: EventInput, session: Db):
    locked_project(session, project_id)
    event = Event(
        project_id=project_id, **payload.model_dump(exclude={"participants", "attachments"})
    )
    event.participants = [Participant(**p.model_dump()) for p in payload.participants]
    event.attachments = [
        Attachment(**a.model_dump(exclude={"url"}), url=str(a.url)) for a in payload.attachments
    ]
    session.add(event)
    session.commit()
    return {"id": event.id, "participant_count": len(payload.participants)}


@router.post("/{project_id}/indicators", response_model=IndicatorResponse, status_code=201)
def create_indicator(project_id: ProjectId, payload: IndicatorInput, session: Db):
    locked_project(session, project_id)
    event = session.scalar(
        select(Event.id).where(Event.id == payload.event_id, Event.project_id == project_id)
    )
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found in this project")
    indicator = Indicator(project_id=project_id, **payload.model_dump())
    session.add(indicator)
    session.commit()
    session.refresh(indicator)
    return {
        **IndicatorInput.model_validate(payload).model_dump(),
        "id": indicator.id,
        **calculate_deviation(indicator.value, indicator.target_value),
    }
