from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from sqlalchemy import select

from app import examples
from app.api.projects import locked_project
from app.database import Db
from app.models import Report
from app.reporting import build_report
from app.schemas import ReportInput, ReportResponse

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.post("", response_model=ReportResponse, status_code=201)
def create_report(payload: ReportInput, session: Db):
    project = locked_project(session, payload.project_id)
    report = Report(
        **payload.model_dump(),
        status="черновик",
        **build_report(session, project, payload.period_start, payload.period_end),
    )
    session.add(report)
    session.commit()
    session.refresh(report)
    return report


@router.post(
    "/{report_id}/submit",
    response_model=ReportResponse,
    responses={200: {"content": {"application/json": {"example": examples.APPROVED_REPORT}}}},
)
def submit_report(report_id: Annotated[str, Path(examples=["rep_demo"])], session: Db):
    project_id = session.scalar(select(Report.project_id).where(Report.id == report_id))
    if project_id is None:
        raise HTTPException(status_code=404, detail="Report not found")
    project = locked_project(session, project_id)
    report = session.scalar(
        select(Report)
        .where(Report.id == report_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if report.status == "утверждён":
        raise HTTPException(status_code=409, detail="Report already submitted")
    result = build_report(session, project, report.period_start, report.period_end)
    if result["completeness_pct"] < 90:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Report completeness must be at least 90%",
                "completeness_pct": result["completeness_pct"],
                "warnings": result["summary"]["warnings"],
            },
        )
    report.summary = result["summary"]
    report.completeness_pct = result["completeness_pct"]
    report.snapshot = result["snapshot"]
    report.status = "утверждён"
    session.commit()
    session.refresh(report)
    return report
