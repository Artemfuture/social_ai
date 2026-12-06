from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest


@pytest.mark.parametrize(
    "value,target,expected,has_warning",
    [
        (5, 10, -50.0, True),
        (15, 10, 50.0, True),
        (13, 10, 30.0, False),
        (7, 10, -30.0, False),
        (10, 10, 0.0, False),
        (5, 0, None, True),
        (5, None, None, True),
        (0, 10, -100.0, True),
    ],
)
def test_deviation(value, target, expected, has_warning):
    from app.domain.calculations import calculate_deviation

    result = calculate_deviation(Decimal(value), None if target is None else Decimal(target))
    assert result["deviation_pct"] == expected
    assert bool(result["warning"]) is has_warning


def complete_data():
    from app.domain.calculations import EventData, IndicatorData, ProjectData

    p = ProjectData("p1", "Проект", "ФПГ-2026-1", date(2026, 1, 1), date(2026, 12, 31))
    e = EventData("e1", "p1", "Встреча", date(2026, 2, 1), "Описание", 1, 1)
    i = IndicatorData("i1", "p1", "Консультации", "количественный", Decimal(0), "шт", "e1", None)
    return p, e, i


def test_completeness_is_independent_of_target_and_counts_zero_value():
    from app.domain.calculations import calculate_report

    p, e, i = complete_data()
    result = calculate_report(p, [e], [i])
    assert result["completeness_pct"] == 100
    assert result["summary"]["indicators_total"] == 1
    assert result["summary"]["indicators_with_target"] == 0
    assert result["summary"]["warnings"]


def test_missing_event_description_and_participants_are_separate_checks():
    from app.domain.calculations import calculate_report

    p, e, i = complete_data()
    assert calculate_report(p, [replace(e, description="")], [i])["completeness_pct"] == 93
    assert (
        calculate_report(p, [replace(e, description="", participant_count=0)], [i])[
            "completeness_pct"
        ]
        == 86
    )


def test_half_up_rounding():
    from app.domain.calculations import calculate_report

    p, e, i = complete_data()
    events = [replace(e, description=""), replace(e, id="e2", description="")]
    indicators = [i, replace(i, id="i2", event_id="e2")]
    # 4 + 2*5 + 2*5 = 24 checks, three missing: 21/24 = 87.5%.
    assert calculate_report(replace(p, name=""), events, indicators)["completeness_pct"] == 88


@pytest.mark.parametrize(
    "empty_events,empty_indicators", [(True, True), (True, False), (False, True)]
)
def test_missing_either_data_set_means_zero_completeness(empty_events, empty_indicators):
    from app.domain.calculations import calculate_report

    p, e, i = complete_data()
    result = calculate_report(p, [] if empty_events else [e], [] if empty_indicators else [i])
    assert result["completeness_pct"] == 0


def test_wrong_project_event_is_not_a_valid_indicator_reference():
    from app.domain.calculations import calculate_report

    p, e, i = complete_data()
    result = calculate_report(p, [e], [replace(i, project_id="another")])
    assert result["completeness_pct"] == 93
