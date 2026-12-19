from app import demo_data


def _temporal_result(client):
    res = client.post("/ai/temporal", json=demo_data.temporal_request().model_dump(mode="json"))
    from app.schemas.temporal import TemporalResult

    return TemporalResult.model_validate(res.json()["result"])


def _post(client, req):
    return client.post("/ai/document", json=req.model_dump(mode="json"))


def test_supplement_returns_only_ai_parts(client):
    req = demo_data.supplement_request(_temporal_result(client))
    body = _post(client, req).json()
    result = body["result"]

    assert body["success"] is True and body["next_action"] == "AWAIT_OFFICER_REVIEW"
    assert result["document_type"] == "SUPPLEMENT_REQUEST"
    assert set(result) == {
        "document_type",
        "change_summary",
        "opinion",
        "recommendation",
        "evidence_ids",
        "disclaimer",
    }
    assert result["evidence_ids"] == ["EV-0007", "EV-0008", "EV-0009"]
    assert any(o["basis"] == "FARMER_REPORTED" for o in result["opinion"])


def test_inspection_register_opinion_and_unconfirmed(client):
    body = _post(client, demo_data.inspection_request()).json()
    result = body["result"]

    assert result["document_type"] == "INSPECTION_REGISTER"
    assert result["unconfirmed_items"] == [
        {
            "item_id": "S-05",
            "label": "낙과 확인",
            "reason": "낙과 일부가 수거되어 범위 확인 불가",
            "damage_item_no": None,
        }
    ]
    text = " ".join(o["text"] for o in result["opinion"])
    assert "1,650㎡" in text and "1,800㎡" in text
    assert all(
        o["basis"] in {"FIELD_CONFIRMED", "PHOTO_OBSERVED", "FARMER_REPORTED"}
        for o in result["opinion"]
    )


def test_document_evidence_ids_come_from_request(client):
    req = demo_data.inspection_request()
    allowed = {e.evidence_id for o in req.observations for e in o.evidences}
    allowed |= set(req.inspection.evidence_ids)
    result = _post(client, req).json()["result"]
    used = {i for o in result["opinion"] for i in o["evidence_ids"]}
    assert used <= allowed


def test_missing_area_is_listed_as_unconfirmed(client):
    req = demo_data.inspection_request()
    req.inspection.item_results = []
    items = _post(client, req).json()["result"]["unconfirmed_items"]
    assert {
        "item_id": None,
        "label": "① 노지감귤 실제 피해물량",
        "reason": "미측정",
        "damage_item_no": 1,
    } in items
