"""Fictional examples used by OpenAPI and the demo fixture."""

PROJECT = {
    "name": "Помощь рядом",
    "fpg_grant_id": "ФПГ-2026-123",
    "start_date": "2026-01-01",
    "end_date": "2026-12-31",
    "org_size": 5,
    "description": "Социальные консультации",
}
PROJECT_RESPONSE = {"id": "proj_demo", "status": "active", **PROJECT}
EVENT = {
    "title": "День консультаций",
    "date": "2026-02-15",
    "location": "Центр помощи",
    "description": "Проведены индивидуальные консультации.",
    "participants": [{"pseudonym": "P-A1B2C3D4", "category": "благополучатель"}],
    "attachments": [
        {
            "file_name": "results.pdf",
            "material_type": "документ",
            "url": "https://example.com/results.pdf",
        }
    ],
}
INDICATOR = {
    "name": "Количество консультаций",
    "indicator_type": "количественный",
    "value": 5.0,
    "target_value": 10.0,
    "unit": "шт",
    "period": "месяц",
    "event_id": "evt_demo",
}
INDICATOR_RESPONSE = {
    "id": "ind_demo",
    **INDICATOR,
    "deviation_pct": -50.0,
    "warning": "Фактическое значение ниже целевого более чем на 30%",
}
REPORT = {"project_id": "proj_demo", "period_start": "2026-02-01", "period_end": "2026-02-28"}
SUMMARY = {
    "indicators_total": 1,
    "indicators_with_target": 1,
    "warnings": ["Показатель ind_demo: Фактическое значение ниже целевого более чем на 30%"],
}
REPORT_RESPONSE = {
    "id": "rep_demo",
    **REPORT,
    "status": "черновик",
    "summary": SUMMARY,
    "completeness_pct": 100,
}
APPROVED_REPORT = {**REPORT_RESPONSE, "status": "утверждён"}
