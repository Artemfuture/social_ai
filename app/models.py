from datetime import date as CalendarDate
from datetime import datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def new_id() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("org_size BETWEEN 1 AND 50", name="ck_projects_org_size"),
        CheckConstraint("end_date >= start_date", name="ck_projects_dates"),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200))
    fpg_grant_id: Mapped[str] = mapped_column(String(64))
    start_date: Mapped[CalendarDate] = mapped_column(Date)
    end_date: Mapped[CalendarDate] = mapped_column(Date)
    org_size: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="active", server_default="active")


class ProjectHistory(Base):
    __tablename__ = "project_history"
    __table_args__ = (Index("ix_project_history_project_id", "project_id"),)
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"))
    field_name: Mapped[str] = mapped_column(String(64))
    old_value: Mapped[object | None] = mapped_column(JSON, nullable=True)
    new_value: Mapped[object | None] = mapped_column(JSON, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        UniqueConstraint("id", "project_id", name="uq_events_id_project"),
        Index("ix_events_project_date", "project_id", "date"),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"))
    title: Mapped[str] = mapped_column(String(200))
    date: Mapped[CalendarDate] = mapped_column(Date)
    location: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text)
    participants: Mapped[list["Participant"]] = relationship(cascade="all, delete-orphan")
    attachments: Mapped[list["Attachment"]] = relationship(cascade="all, delete-orphan")


class Participant(Base):
    __tablename__ = "participants"
    __table_args__ = (
        UniqueConstraint("event_id", "pseudonym", name="uq_participants_event_pseudonym"),
        CheckConstraint("length(pseudonym) = 10", name="ck_participants_pseudonym_length"),
        Index("ix_participants_event_id", "event_id"),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    pseudonym: Mapped[str] = mapped_column(String(10))
    category: Mapped[str] = mapped_column(String(100))


class Attachment(Base):
    __tablename__ = "attachments"
    __table_args__ = (Index("ix_attachments_event_id", "event_id"),)
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    file_name: Mapped[str] = mapped_column(String(255))
    material_type: Mapped[str] = mapped_column(String(100))
    url: Mapped[str] = mapped_column(Text)


class Indicator(Base):
    __tablename__ = "indicators"
    __table_args__ = (
        ForeignKeyConstraint(
            ["event_id", "project_id"],
            ["events.id", "events.project_id"],
            name="fk_indicators_event_project",
        ),
        CheckConstraint(
            "indicator_type IN ('количественный','качественный')", name="ck_indicators_type"
        ),
        CheckConstraint(
            "indicator_type <> 'качественный' OR value BETWEEN 1 AND 5",
            name="ck_indicators_qualitative",
        ),
        CheckConstraint("target_value IS NULL OR target_value >= 0", name="ck_indicators_target"),
        Index("ix_indicators_project_event", "project_id", "event_id"),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"))
    event_id: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    indicator_type: Mapped[str] = mapped_column(String(32))
    value: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    target_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    unit: Mapped[str] = mapped_column(String(100))
    period: Mapped[str] = mapped_column(String(100))


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("period_end >= period_start", name="ck_reports_period"),
        CheckConstraint("completeness_pct BETWEEN 0 AND 100", name="ck_reports_completeness"),
        CheckConstraint("status IN ('черновик','утверждён')", name="ck_reports_status"),
        CheckConstraint(
            "status <> 'утверждён' OR completeness_pct >= 90", name="ck_reports_submit"
        ),
        Index("ix_reports_project_id", "project_id"),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"))
    period_start: Mapped[CalendarDate] = mapped_column(Date)
    period_end: Mapped[CalendarDate] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), default="черновик", server_default="черновик")
    summary: Mapped[dict] = mapped_column(JSON)
    completeness_pct: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[dict] = mapped_column(JSON)
