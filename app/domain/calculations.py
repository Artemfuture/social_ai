"""Pure deterministic reporting calculations. No HTTP, database, or ORM imports."""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class ProjectData:
    id: str
    name: str
    fpg_grant_id: str
    start_date: date | None
    end_date: date | None


@dataclass(frozen=True)
class EventData:
    id: str
    project_id: str
    title: str
    date: date | None
    description: str
    participant_count: int
    attachment_count: int


@dataclass(frozen=True)
class IndicatorData:
    id: str
    project_id: str
    name: str
    indicator_type: str
    value: Decimal | None
    unit: str
    event_id: str
    target_value: Decimal | None


def calculate_deviation(value: Decimal, target_value: Decimal | None) -> dict:
    if target_value is None:
        return {"deviation_pct": None, "warning": "Целевое значение не задано"}
    if target_value <= 0:
        return {"deviation_pct": None, "warning": "Целевое значение должно быть больше нуля"}
    deviation = Decimal(100) * (value - target_value) / target_value
    warning = None
    if abs(deviation) > 30:
        direction = "ниже" if deviation < 0 else "выше"
        warning = f"Фактическое значение {direction} целевого более чем на 30%"
    return {
        "deviation_pct": float(deviation.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "warning": warning,
    }


def _checks(project: ProjectData, events: list[EventData], indicators: list[IndicatorData]):
    checks = [
        (bool(project.name.strip()), "Проект: не заполнено name"),
        (bool(project.fpg_grant_id.strip()), "Проект: не заполнено fpg_grant_id"),
        (project.start_date is not None, "Проект: не заполнено start_date"),
        (project.end_date is not None, "Проект: не заполнено end_date"),
    ]
    for event in events:
        for field, filled in (
            ("title", bool(event.title.strip())),
            ("date", event.date is not None),
            ("description", bool(event.description.strip())),
            ("participants", event.participant_count > 0),
            ("attachments", event.attachment_count > 0),
        ):
            checks.append((filled, f"Мероприятие {event.id}: не заполнено {field}"))
    valid_events = {e.id for e in events if e.project_id == project.id}
    for indicator in indicators:
        for field, filled in (
            ("name", bool(indicator.name.strip())),
            ("indicator_type", indicator.indicator_type in {"количественный", "качественный"}),
            ("value", indicator.value is not None),
            ("unit", bool(indicator.unit.strip())),
            ("event_id", indicator.project_id == project.id and indicator.event_id in valid_events),
        ):
            checks.append((filled, f"Показатель {indicator.id}: не заполнено {field}"))
    return checks


def calculate_completeness(
    project: ProjectData, events: list[EventData], indicators: list[IndicatorData]
) -> int:
    if not events or not indicators:
        return 0
    checks = _checks(project, events, indicators)
    percentage = Decimal(100) * sum(filled for filled, _ in checks) / len(checks)
    return int(percentage.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def calculate_report(
    project: ProjectData, events: list[EventData], indicators: list[IndicatorData]
) -> dict:
    events = sorted(events, key=lambda e: (e.date or date.min, e.id))
    indicators = sorted(indicators, key=lambda i: i.id)
    warnings = [message for filled, message in _checks(project, events, indicators) if not filled]
    if not events:
        warnings.append("В периоде нет мероприятий")
    if not indicators:
        warnings.append("В периоде нет показателей")
    for indicator in indicators:
        if indicator.value is not None:
            warning = calculate_deviation(indicator.value, indicator.target_value)["warning"]
            if warning:
                warnings.append(f"Показатель {indicator.id}: {warning}")
    return {
        "summary": {
            "indicators_total": len(indicators),
            "indicators_with_target": sum(
                i.target_value is not None and i.target_value > 0 for i in indicators
            ),
            "warnings": warnings,
        },
        "completeness_pct": calculate_completeness(project, events, indicators),
    }
