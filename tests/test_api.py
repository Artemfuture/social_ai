import pytest
from sqlalchemy import select


def indicator_body(event_id, **changes):
    return {
        "name": "Количество консультаций",
        "indicator_type": "количественный",
        "value": 5,
        "target_value": 10,
        "unit": "шт",
        "period": "месяц",
        "event_id": event_id,
        **changes,
    }


def make_report(client, project_id, **changes):
    return client.post(
        "/api/v1/reports",
        json={
            "project_id": project_id,
            "period_start": "2026-02-01",
            "period_end": "2026-02-28",
            **changes,
        },
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"fpg_grant_id": "FPG-2026-1"},
        {"fpg_grant_id": "ФПГ-26-1"},
        {"end_date": "2025-01-01"},
        {"org_size": 0},
        {"org_size": 51},
        {"name": "A\x00B"},
    ],
)
def test_invalid_project_returns_422(client, project_data, changes):
    assert client.post("/api/v1/projects", json={**project_data, **changes}).status_code == 422


def test_project_history_records_only_changed_fields_and_survives_updates(
    client, project, project_data
):
    path = f"/api/v1/projects/{project['id']}"
    assert client.put(path, json=project_data).status_code == 200
    assert client.get(path + "/history").json() == []
    response = client.put(path, json={**project_data, "name": "Новое имя", "org_size": 8})
    assert response.status_code == 200
    history = client.get(path + "/history").json()
    assert len(history) == 2
    changes = {r["field_name"]: (r["old_value"], r["new_value"]) for r in history}
    assert changes == {"name": (project_data["name"], "Новое имя"), "org_size": (5, 8)}
    assert all(r["timestamp"] for r in history)
    client.put(path, json={**project_data, "name": "Ещё одно имя", "org_size": 8})
    assert len(client.get(path + "/history").json()) == 3


def test_history_serializes_dates_as_iso(client, project, project_data):
    path = f"/api/v1/projects/{project['id']}"
    client.put(path, json={**project_data, "start_date": "2026-01-02"})
    row = client.get(path + "/history").json()[0]
    assert (row["old_value"], row["new_value"]) == ("2026-01-01", "2026-01-02")


@pytest.mark.parametrize("changes", [{"title": " "}, {"date": ""}, {"date": None}])
def test_invalid_event_returns_422(client, project, event_data, changes):
    assert (
        client.post(
            f"/api/v1/projects/{project['id']}/events", json={**event_data, **changes}
        ).status_code
        == 422
    )


def test_event_pseudonyms_are_normalized_and_counted(client, project, event_data, db_factory):
    from app.models import Participant

    response = client.post(f"/api/v1/projects/{project['id']}/events", json=event_data)
    assert response.status_code == 201
    assert response.json()["participant_count"] == 1
    with db_factory() as session:
        assert session.scalar(select(Participant.pseudonym)) == "P-A1B2C3D4"


@pytest.mark.parametrize(
    "participant",
    [
        {"pseudonym": "Иван Иванов", "category": "волонтёр"},
        {"pseudonym": "P-1234", "category": "волонтёр"},
        {"pseudonym": "P-GGGGGGGG", "category": "волонтёр"},
        {"pseudonym": "P-12345678", "category": "волонтёр", "full_name": "Иван Иванов"},
    ],
)
def test_personal_participant_fields_and_invalid_pseudonyms_are_rejected(
    client, project, event_data, participant
):
    event_data["participants"] = [participant]
    assert (
        client.post(f"/api/v1/projects/{project['id']}/events", json=event_data).status_code == 422
    )


def test_duplicate_pseudonyms_in_event_are_rejected(client, project, event_data):
    event_data["participants"].append({"pseudonym": "P-A1B2C3D4", "category": "волонтёр"})
    assert (
        client.post(f"/api/v1/projects/{project['id']}/events", json=event_data).status_code == 422
    )


def test_indicator_response_matches_assignment(client, project, event):
    response = client.post(
        f"/api/v1/projects/{project['id']}/indicators", json=indicator_body(event["id"])
    )
    assert response.status_code == 201
    body = response.json()
    assert body["value"] == 5.0
    assert body["target_value"] == 10.0
    assert body["deviation_pct"] == -50.0
    assert body["warning"] == "Фактическое значение ниже целевого более чем на 30%"


@pytest.mark.parametrize("target", [None, 0])
def test_missing_or_zero_target_is_warning_not_error(client, project, event, target):
    response = client.post(
        f"/api/v1/projects/{project['id']}/indicators",
        json=indicator_body(event["id"], target_value=target),
    )
    assert response.status_code == 201
    assert response.json()["deviation_pct"] is None
    assert response.json()["warning"]


@pytest.mark.parametrize(
    "changes",
    [
        {"indicator_type": "качественный", "value": 0},
        {"indicator_type": "качественный", "value": 6},
        {"value": "NaN"},
        {"value": "Infinity"},
        {"value": "1e30"},
        {"target_value": -1},
    ],
)
def test_invalid_indicator_values_are_422(client, project, event, changes):
    assert (
        client.post(
            f"/api/v1/projects/{project['id']}/indicators",
            json=indicator_body(event["id"], **changes),
        ).status_code
        == 422
    )


def test_cross_project_event_is_404(client, project, event, project_data):
    other = client.post("/api/v1/projects", json=project_data).json()
    response = client.post(
        f"/api/v1/projects/{other['id']}/indicators", json=indicator_body(event["id"])
    )
    assert response.status_code == 404


def test_unknown_resources_are_404(client, project, project_data, event_data):
    assert client.post("/api/v1/projects/missing/events", json=event_data).status_code == 404
    assert client.put("/api/v1/projects/missing", json=project_data).status_code == 404
    assert client.get("/api/v1/projects/missing/history").status_code == 404
    assert (
        client.post(
            f"/api/v1/projects/{project['id']}/indicators", json=indicator_body("missing")
        ).status_code
        == 404
    )
    assert make_report(client, "missing").status_code == 404
    assert client.post("/api/v1/reports/missing/submit").status_code == 404


def test_report_lifecycle_and_missing_target_not_penalized(client, project, event):
    client.post(
        f"/api/v1/projects/{project['id']}/indicators",
        json=indicator_body(event["id"], target_value=None),
    )
    response = make_report(client, project["id"])
    assert response.status_code == 201
    report = response.json()
    assert report["status"] == "черновик"
    assert report["completeness_pct"] == 100
    assert report["summary"]["indicators_total"] == 1
    assert report["summary"]["indicators_with_target"] == 0
    assert report["summary"]["warnings"]
    url = f"/api/v1/reports/{report['id']}/submit"
    approved = client.post(url)
    assert approved.status_code == 200
    assert approved.json()["status"] == "утверждён"
    assert client.post(url).status_code == 409


def test_incomplete_report_is_not_submitted(client, project, event_data):
    event_data.update(description="", participants=[])
    event = client.post(f"/api/v1/projects/{project['id']}/events", json=event_data).json()
    client.post(f"/api/v1/projects/{project['id']}/indicators", json=indicator_body(event["id"]))
    report = make_report(client, project["id"]).json()
    assert report["completeness_pct"] == 86
    assert client.post(f"/api/v1/reports/{report['id']}/submit").status_code == 400


def test_submit_rechecks_current_project_data(client, project, event_data, project_data):
    event_data["description"] = ""
    event = client.post(f"/api/v1/projects/{project['id']}/events", json=event_data).json()
    client.post(f"/api/v1/projects/{project['id']}/indicators", json=indicator_body(event["id"]))
    report = make_report(client, project["id"]).json()
    assert report["completeness_pct"] == 93
    client.put(f"/api/v1/projects/{project['id']}", json={**project_data, "name": ""})
    response = client.post(f"/api/v1/reports/{report['id']}/submit")
    assert response.status_code == 400
    assert response.json()["detail"]["completeness_pct"] == 86


def test_period_boundaries_are_inclusive(client, project, event_data):
    for day in ["2026-01-31", "2026-02-01", "2026-02-28", "2026-03-01"]:
        event = client.post(
            f"/api/v1/projects/{project['id']}/events", json={**event_data, "date": day}
        ).json()
        client.post(
            f"/api/v1/projects/{project['id']}/indicators", json=indicator_body(event["id"])
        )
    report = make_report(client, project["id"]).json()
    assert report["summary"]["indicators_total"] == 2
    assert report["completeness_pct"] == 100


def test_empty_period_is_zero_and_rejected(client, project):
    report = make_report(client, project["id"]).json()
    assert report["completeness_pct"] == 0
    assert client.post(f"/api/v1/reports/{report['id']}/submit").status_code == 400


def test_invalid_report_period_is_422(client, project):
    assert make_report(client, project["id"], period_end="2026-01-01").status_code == 422


def test_rounded_completeness_of_90_is_submittable(client, project_data, event_data):
    project_data["name"] = ""
    project = client.post("/api/v1/projects", json=project_data).json()
    event_data["description"] = ""
    for count in [1, 2]:
        event = client.post(f"/api/v1/projects/{project['id']}/events", json=event_data).json()
        for _ in range(count):
            client.post(
                f"/api/v1/projects/{project['id']}/indicators", json=indicator_body(event["id"])
            )
    report = make_report(client, project["id"]).json()
    # 26 of 29 checks filled -> 90% after rounding.
    assert report["completeness_pct"] == 90
    assert client.post(f"/api/v1/reports/{report['id']}/submit").status_code == 200


def test_rejected_update_does_not_add_history(client, project, project_data):
    path = f"/api/v1/projects/{project['id']}"
    response = client.put(path, json={**project_data, "name": "Новое имя", "org_size": 51})
    assert response.status_code == 422
    assert client.get(path + "/history").json() == []


def test_documented_request_examples_execute(client, db_factory, settings):
    from app.seed import seed

    with db_factory() as session:
        seed(session, settings)
    doc = client.get("/openapi.json").json()
    paths = [
        "/api/v1/projects",
        "/api/v1/projects/{project_id}/events",
        "/api/v1/projects/{project_id}/indicators",
        "/api/v1/reports",
    ]
    for path in paths:
        schema = doc["paths"][path]["post"]["requestBody"]["content"]["application/json"]["schema"]
        name = schema["$ref"].rsplit("/", 1)[1]
        payload = doc["components"]["schemas"][name]["examples"][0]
        response = client.post(path.replace("{project_id}", "proj_demo"), json=payload)
        assert response.status_code == 201
