"""Exercise the running API over real HTTP; use a demo-seeded database."""

import json
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def main() -> None:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"

    def request(method, path, payload=None, expected=200):
        data = json.dumps(payload).encode() if payload is not None else None
        req = Request(
            base + path, data=data, method=method, headers={"Content-Type": "application/json"}
        )
        try:
            response = urlopen(req, timeout=10)
        except HTTPError as exc:
            response = exc
        with response:
            body = json.load(response)
            assert response.status == expected, (method, path, response.status, body)
            return body

    request("GET", "/health")
    period = {"period_start": "2026-02-01", "period_end": "2026-02-28"}
    report = request("POST", "/api/v1/reports", {"project_id": "proj_demo", **period}, 201)
    assert report["completeness_pct"] == 100
    assert report["summary"]["indicators_total"] == 1
    path = f"/api/v1/reports/{report['id']}/submit"
    assert request("POST", path)["status"] == "утверждён"
    request("POST", path, expected=409)
    project_data = {
        "name": "HTTP smoke",
        "fpg_grant_id": "ФПГ-2026-999",
        "start_date": "2026-01-01",
        "end_date": "2026-12-31",
        "org_size": 3,
        "description": "Synthetic test project",
    }
    project = request("POST", "/api/v1/projects", project_data, 201)
    path = f"/api/v1/projects/{project['id']}"
    request("PUT", path, {**project_data, "org_size": 4})
    history = request("GET", path + "/history")
    assert len(history) == 1
    assert (history[0]["old_value"], history[0]["new_value"]) == (3, 4)
    event_data = {
        "title": "Test event",
        "date": "2026-02-15",
        "location": "Test location",
        "description": "",
        "participants": [],
        "attachments": [],
    }
    bad = {
        **event_data,
        "participants": [
            {"pseudonym": "P-A1B2C3D4", "category": "волонтёр", "full_name": "Do not save"}
        ],
    }
    request("POST", path + "/events", bad, 422)
    event = request("POST", path + "/events", event_data, 201)
    indicator = {
        "name": "Консультации",
        "indicator_type": "количественный",
        "value": 5,
        "target_value": 10,
        "unit": "шт",
        "period": "месяц",
        "event_id": event["id"],
    }
    result = request("POST", path + "/indicators", indicator, 201)
    assert result["deviation_pct"] == -50.0
    request("POST", path + "/indicators", {**indicator, "event_id": "evt_demo"}, 404)
    incomplete = request("POST", "/api/v1/reports", {"project_id": project["id"], **period}, 201)
    assert incomplete["completeness_pct"] == 79
    request("POST", f"/api/v1/reports/{incomplete['id']}/submit", expected=400)
    print("HTTP smoke passed: project/history, pseudonyms, deviation, reports, 400/404/409/422.")


if __name__ == "__main__":
    main()
