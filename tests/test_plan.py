from app import demo_data
from tests.analysis_fixtures.review import mock_review
from tests.analysis_fixtures.temporal import mock_temporal


def _full_request():
    review = demo_data.review_request(reinforced=True)
    temporal = demo_data.temporal_request()
    from app.agents.temporal import area_changes
    from app.schemas.review import ReviewResult
    from app.schemas.temporal import TemporalResult

    review_result = ReviewResult(**dict(mock_review(review)))
    temporal_result = TemporalResult(
        **dict(mock_temporal(temporal)),
        current_observation_id="OBS-0003",
        compared_observation_ids=["OBS-0001", "OBS-0002"],
        area_changes=area_changes(temporal),
        evidence_ids=[],
    )
    return demo_data.plan_request(review_result, temporal_result)


def _post(client, req):
    return client.post("/ai/plan", json=req.model_dump(mode="json"))


def test_plan_checklist_and_minutes(client):
    body = _post(client, _full_request()).json()
    result = body["result"]

    assert body["success"] is True and body["next_action"] == "READY_FOR_ALLOCATION"
    ids = [c["item_id"] for c in result["checklist"]]
    assert ids[:4] == ["C-01", "C-02", "C-03-01", "C-04"]
    measure = result["checklist"][2]
    assert measure["input_type"] == "MEASUREMENT" and measure["damage_item_no"] == 1
    assert all(i.startswith("S-") for i in ids[4:]) and len(ids) > 4
    expected = {"LOW": 30, "MEDIUM": 60, "HIGH": 90}[result["complexity"]]
    assert result["estimated_minutes"] == expected


def test_priority_reasons_from_code_and_analysis(client):
    req = _full_request()
    req.admin_urgent = True
    types = [r["type"] for r in _post(client, req).json()["result"]["priority_reasons"]]
    assert types[:2] == ["ADMIN_URGENT", "WAITING_DAYS"]
    assert "DAMAGE_EXPANSION" in types


def test_plan_without_previous_results(client):
    body = _post(client, demo_data.plan_request()).json()
    assert body["success"] is True
    assert "JEJU" not in body["result"]["history_summary"]
