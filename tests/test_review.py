from app import demo_data


def _post(client, req):
    return client.post("/ai/review", json=req.model_dump(mode="json"))


def test_initial_photos_request_more_evidence(client):
    req = demo_data.review_request()
    body = _post(client, req).json()

    assert body["success"] is True and body["mode"] == "mock"
    assert body["next_action"] == "REQUEST_MORE_EVIDENCE"
    missing = {m["type"] for m in body["result"]["missing_evidence"]}
    assert missing == {"WHOLE_TREE", "FIELD_OVERVIEW"}
    assert body["result"]["recheck_recommended"] is True
    assert "missing_fields" not in body["result"]


def test_reinforced_photos_ready_to_submit(client):
    body = _post(client, demo_data.review_request(reinforced=True)).json()
    assert body["next_action"] == "READY_TO_SUBMIT"
    assert body["result"]["missing_evidence"] == []


def test_evidence_ids_come_from_request(client):
    req = demo_data.review_request(reinforced=True)
    allowed = {e.evidence_id for e in req.observation.evidences}
    result = _post(client, req).json()["result"]

    used = {i for f in result["observed_damage"] for i in f["evidence_ids"]}
    used |= {i for s in result["satisfied_evidence"] for i in s["evidence_ids"]}
    used |= {q["evidence_id"] for q in result["evidence_quality"]}
    assert used and used <= allowed


def test_empty_report_fields_do_not_block(client):
    req = demo_data.review_request()
    req.report.crop_type = None
    req.report.disaster_type = None
    assert _post(client, req).json()["success"] is True


def test_invalid_request_returns_common_422(client):
    res = client.post("/ai/review", json={"report": {"report_id": "JEJU-2026-0001"}})
    body = res.json()
    assert res.status_code == 422
    assert body["success"] is False and body["next_action"] == "MANUAL_INPUT"
    assert body["report_id"] == "JEJU-2026-0001"
    assert body["errors"][0]["code"] == "INVALID_REQUEST"
    assert body["errors"][0]["field"] == "observation"


def test_live_mode_not_implemented_falls_back_to_manual_input(client):
    from app.config import Settings, get_settings
    from app.main import app

    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, ai_mode="live")
    body = _post(client, demo_data.review_request()).json()
    assert body["success"] is False and body["mode"] == "live"
    assert body["next_action"] == "MANUAL_INPUT"
    assert body["errors"][0]["code"] == "NOT_IMPLEMENTED"
