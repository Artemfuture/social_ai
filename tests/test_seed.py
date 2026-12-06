import pytest
from sqlalchemy import func, select


def test_seed_is_idempotent_and_demo_report_is_complete(db_factory, settings):
    from app.models import Event, Indicator, Participant, Project, Report
    from app.seed import seed

    with db_factory() as session:
        seed(session, settings)
        seed(session, settings)
        assert session.scalar(select(func.count()).select_from(Project)) == 2
        assert session.scalar(select(func.count()).select_from(Event)) == 2
        assert session.scalar(select(func.count()).select_from(Indicator)) == 2
        assert session.scalar(select(func.count()).select_from(Participant)) == 2
        report = session.get(Report, "rep_demo")
        assert report.completeness_pct == 100
        assert report.summary["indicators_total"] == 1


def test_demo_seed_disabled_in_production(db_factory, settings):
    from app.seed import seed

    settings.app_env = "production"
    with db_factory() as session, pytest.raises(RuntimeError, match="production"):
        seed(session, settings)
