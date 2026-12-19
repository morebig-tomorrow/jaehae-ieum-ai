from app import demo_data
from tests.analysis_fixtures.review import mock_review


def _full_request():
    from app.schemas.review import ReviewResult

    review = demo_data.review_request(reinforced=True)
    return demo_data.plan_request(ReviewResult(**dict(mock_review(review))))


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
    assert "DAMAGE_EXPANSION" not in types


def test_plan_without_previous_results(client):
    body = _post(client, demo_data.plan_request()).json()
    assert body["success"] is True
    assert "JEJU" not in body["result"]["history_summary"]


def test_plan_rejects_follow_up_observation(client):
    """추가 피해 기록(FOLLOW_UP)은 받지 않는다."""
    body = demo_data.plan_request().model_dump(mode="json")
    body["observations"][0]["observation_type"] = "FOLLOW_UP"
    res = _post_json(client, body)
    assert res.status_code == 422


def test_temporal_endpoint_is_gone(client):
    assert client.post("/ai/temporal", json={}).status_code == 404


def _post_json(client, body):
    return client.post("/ai/plan", json=body)
